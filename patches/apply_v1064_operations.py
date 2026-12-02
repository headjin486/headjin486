#!/usr/bin/env python3
"""Apply narrow operations polish to v0.10.63. No schema, permissions or security-rule changes."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]).resolve()
pkg=root/'app/src/main/java/com/earthunlock/app'
res=root/'app/src/main/res'
def replace(path, old, new):
    s=path.read_text(encoding='utf-8')
    assert s.count(old)==1, (str(path),old)
    path.write_text(s.replace(old,new,1),encoding='utf-8')
def write(path,s):
    assert not path.exists(), path
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(s,encoding='utf-8')
# Single map source for both views. Preserve existing cache if writable.
write(pkg/'EarthMapSource.kt','''package com.earthunlock.app

import android.content.Context
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import java.io.File

/** Keep source configuration in one place. Do not prefetch or use another server on failure. */
internal object EarthMapSource {
    @Synchronized fun configure(context: Context) {
        val config = Configuration.getInstance()
        val version = context.packageManager.getPackageInfo(context.packageName, 0).versionName
        config.userAgentValue = "MY-EARTH/$version (Android; ${context.packageName}; contact: headjin486@gmail.com)"
        config.setTileDownloadThreads(2.toShort())
        // Respect server expiry; do not reduce TTL or send no-cache.
        config.setExpirationOverrideDuration(null)
        config.setExpirationExtendedDuration(0L)
        val existing = runCatching { config.getOsmdroidTileCache(context) }.getOrNull()
        if (existing == null || !existing.isDirectory || !existing.canWrite()) {
            val base = File(context.filesDir, "osmdroid")
            val tiles = File(base, "tiles")
            if (tiles.mkdirs() || tiles.isDirectory) {
                config.setOsmdroidBasePath(base)
                config.setOsmdroidTileCache(tiles)
            }
        }
    }
    fun tileSource() = TileSourceFactory.MAPNIK
}
''')
main=pkg/'MainActivity.kt'
replace(main,'Configuration.getInstance().userAgentValue = "MY EARTH/0.10.28 (Android; com.earthunlock.app; contact: headjin486@gmail.com)"','EarthMapSource.configure(this)')
replace(main,'setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true)','setTileSource(EarthMapSource.tileSource()); setMultiTouchControls(true)')
replace(main,'import org.osmdroid.config.Configuration\n','')
replace(main,'import org.osmdroid.tileprovider.tilesource.TileSourceFactory\n','')
timeline=pkg/'TimelineActivity.kt'
replace(timeline,'import org.osmdroid.tileprovider.tilesource.TileSourceFactory\n','')
replace(timeline,'        map = MapView(this).apply {','        EarthMapSource.configure(this)\n        map = MapView(this).apply {')
replace(timeline,'setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true)','setTileSource(EarthMapSource.tileSource()); setMultiTouchControls(true)')
replace(main,'            BrandUi.MenuItem(getString(R.string.menu_version, version), R.drawable.ic_brand_info) {','''            BrandUi.MenuItem(getString(R.string.menu_open_source), R.drawable.ic_brand_info) {
                val text = resources.openRawResource(R.raw.osmdroid_license).bufferedReader().use { it.readText() }
                BrandDialog.Builder(this).setTitle(R.string.menu_open_source)
                    .setHeaderIcon(R.drawable.ic_brand_info)
                    .setMessage("osmdroid 6.1.20 — Apache License 2.0\\nhttps://github.com/osmdroid/osmdroid\\n\\n" + text)
                    .setPositiveButton(R.string.close, null).show()
            },
            BrandUi.MenuItem(getString(R.string.menu_version, version), R.drawable.ic_brand_info) {''')
for dirname,label in [('values','Open-source licences'),('values-ko','오픈소스 라이선스'),('values-ja','オープンソースライセンス')]:
    p=res/dirname/'strings.xml'
    replace(p,'</resources>',f'    <string name="menu_open_source">{label}</string>\n</resources>')
license_file=Path(__file__).with_name('apache-2.0.txt')
shutil.copyfile(license_file,res/'raw/osmdroid_license.txt')
# A conservative stationary fast path: only automatic job, same UID/database origin,
# unchanged local monotonic counters, verified latest server document, bounded full rescan.
write(pkg/'IdleBackupCheckpoint.kt','''package com.earthunlock.app

internal data class BackupLocalState(val uid: String, val origin: String, val cells: Long, val points: Long)
internal data class BackupServerState(val document: String, val seconds: Long, val nanos: Int)
internal data class IdleBackupCheckpoint(
    val local: BackupLocalState, val remote: BackupServerState, val fullScanElapsed: Long
) {
    fun maySkip(now: Long, current: BackupLocalState, server: BackupServerState?): Boolean =
        now >= fullScanElapsed && now - fullScanElapsed < 24L * 60 * 60 * 1000 &&
            current == local && server != null && server == remote
}
''')
backup=pkg/'FirebaseBackupManager.kt'
replace(backup,'    @Volatile private var lastSyncAt = 0L','    @Volatile private var lastSyncAt = 0L\n    @Volatile private var idleCheckpoint: IdleBackupCheckpoint? = null')
for sig in ['    fun setEnabled(context: Context, enabled: Boolean) {','    fun disableTimeline(context: Context) {','    fun deleteCloudBackup(onComplete: (Boolean) -> Unit) {']:
    replace(backup,sig,sig+'\n        idleCheckpoint = null')
replace(backup,'    fun enableTimeline(context: Context): Boolean {','    fun enableTimeline(context: Context): Boolean {\n        idleCheckpoint = null')
replace(backup,'                val full = isTimelineEnabled(context)','                idleCheckpoint = null // Manual/open-app restore always keeps the complete path.\n                val full = isTimelineEnabled(context)')
replace(backup,'''        return try {
            TrackStore(context).use { mergeAndUpload(context, uid, it, true) {} }
        } finally { busy.set(false) }
    }''','''        return try {
            TrackStore(context).use { store ->
                val before = localState(uid, store)
                val prior = idleCheckpoint
                if (prior != null && prior.local == before && canSync(context,uid,true)) {
                    val remote = runCatching { latestServerState(uid) }.getOrNull()
                    if (prior.maySkip(SystemClock.elapsedRealtime(), before, remote) &&
                        canSync(context,uid,true) && localState(uid,store) == before) {
                        // Neither upload nor advance last-success markers. A full scan is
                        // still forced within 24h and whenever local or remote changes.
                        return@use true
                    }
                }
                idleCheckpoint = null
                var fullConfirmed = false
                val success = mergeAndUpload(context, uid, store, true, {}, { fullConfirmed = it })
                if (success && fullConfirmed && canSync(context,uid,true) && localState(uid,store) == before) {
                    val remote = runCatching { latestServerState(uid) }.getOrNull()
                    if (remote != null && canSync(context,uid,true) && localState(uid,store) == before)
                        idleCheckpoint = IdleBackupCheckpoint(before, remote, SystemClock.elapsedRealtime())
                }
                success
            }
        } finally { busy.set(false) }
    }

    private fun localState(uid: String, store: TrackStore) =
        BackupLocalState(uid, store.timelineOrigin(), store.exploredCellCount(), store.timelineBackupUpper())

    private fun latestServerState(uid: String): BackupServerState? {
        // Single-field query also notices incomplete writes that have not yet
        // updated the status document. No additional Firestore index or rule.
        val last = waitFor(FirebaseFirestore.getInstance()
            .collection("exploration_backups").document(uid).collection("chunks")
            .orderBy("updatedAt", com.google.firebase.firestore.Query.Direction.DESCENDING)
            .limit(1).get(Source.SERVER)).documents.firstOrNull() ?: return null
        val time = last.getTimestamp("updatedAt") ?: return null
        return BackupServerState(last.id,time.seconds,time.nanoseconds)
    }''')
# Add optional callback BEFORE onStatus to preserve all existing trailing-lambda calls.
replace(backup,'private fun mergeAndUpload(context: Context, uid: String, store: TrackStore, full: Boolean, onStatus: (String) -> Unit): Boolean','private fun mergeAndUpload(context: Context, uid: String, store: TrackStore, full: Boolean, onStatus: (String) -> Unit, onConfirmed: (Boolean) -> Unit = {}): Boolean')
replace(backup,'                onStatus(context.getString(syncTimeline(context,uid,chunks,store,onStatus)))','''                val result = syncTimeline(context,uid,chunks,store,onStatus)
                onConfirmed(result == R.string.backup_full_success)
                onStatus(context.getString(result))''')
# Existing deletion path invalidates the fast path even when not using deleteCloudBackup.
replace(backup,'    fun deleteAccountAndCloudData(context: Context, onComplete: (Boolean, String?) -> Unit) {','    fun deleteAccountAndCloudData(context: Context, onComplete: (Boolean, String?) -> Unit) {\n        idleCheckpoint = null')
# Version and static checks.
for p in [root/'app/build.gradle.kts',root/'scripts/verify-play-release-policy.py',root/'scripts/verify-v1061-continuity.py']:
    replace(p,'versionCode = 116','versionCode = 117')
    replace(p,'versionName = "0.10.63"','versionName = "0.10.64"')
write(root/'app/src/test/java/com/earthunlock/app/IdleBackupCheckpointTest.kt','''package com.earthunlock.app
import org.junit.Assert.*
import org.junit.Test

class IdleBackupCheckpointTest {
    private val local = BackupLocalState("uid","origin",100,50)
    private val remote = BackupServerState("doc",100,1)
    private val checkpoint = IdleBackupCheckpoint(local,remote,10)
    @Test fun unchangedAutomaticCanSkip() = assertTrue(checkpoint.maySkip(11, local, remote))
    @Test fun newRecordsOrCellsRequireFullScan() {
        assertFalse(checkpoint.maySkip(11,local.copy(cells=101),remote))
        assertFalse(checkpoint.maySkip(11,local.copy(points=51),remote))
    }
    @Test fun accountOrOriginChangeRequiresFullScan() {
        assertFalse(checkpoint.maySkip(11,local.copy(uid="other"),remote))
        assertFalse(checkpoint.maySkip(11,local.copy(origin="new"),remote))
    }
    @Test fun changedOrUnknownRemoteRequiresFullScan() {
        assertFalse(checkpoint.maySkip(11,local,remote.copy(nanos=2)))
        assertFalse(checkpoint.maySkip(11,local,remote.copy(document="new")))
        assertFalse(checkpoint.maySkip(11,local,null))
    }
    @Test fun fullScanDeadlineAndClockReset() {
        assertFalse(checkpoint.maySkip(10+24*60*60*1000L,local,remote))
        assertFalse(checkpoint.maySkip(9,local,remote))
    }
}
''')
# Long-idle precision probes only: preserve moving/hold requests and fallback without sensor.
power=pkg/'TrackingPowerPolicy.kt'
replace(power,'    private var lastMovement: Long? = null','    private var lastMovement: Long? = null\n    private var idleSince: Long? = null')
replace(power,'        lastMovement = null\n        deadline = now + if (probe) 25_000L else 60_000L','        lastMovement = null\n        if (!probe) idleSince = null\n        deadline = now + if (probe) 25_000L else 60_000L')
replace(power,'        lastMovement = now\n        deadline','        lastMovement = now\n        idleSince = null\n        deadline')
replace(power,'        deadline = now + if (motionSensorArmed) 120_000L else 60_000L','''        val since = idleSince ?: now.also { idleSince = it }
        // Keep the independent balanced-location subscription and motion trigger.
        // Never extend the fallback on devices where the trigger cannot be armed.
        val interval = when {
            !motionSensorArmed -> 60_000L
            now - since >= 30 * 60_000L -> 300_000L
            now - since >= 10 * 60_000L -> 180_000L
            else -> 120_000L
        }
        deadline = now + interval''')
write(root/'app/src/test/java/com/earthunlock/app/LongIdlePowerTest.kt','''package com.earthunlock.app
import org.junit.Assert.*
import org.junit.Test

class LongIdlePowerTest {
    @Test fun longIdleWithArmedSensorUsesBoundedProbes() {
        val s = RecordingPowerState()
        s.start(0); s.rest(60_000,true)
        assertEquals(180_000L,s.deadline)
        s.start(660_000,true); s.rest(685_000,true)
        assertEquals(865_000L,s.deadline)
        s.start(1_860_000,true); s.rest(1_885_000,true)
        assertEquals(2_185_000L,s.deadline)
        s.start(2_185_000,true); s.rest(2_210_000,false)
        assertEquals(2_270_000L,s.deadline)
    }
    @Test fun actualWakeResetsLongIdleAndPreservesShortStop() {
        val s = RecordingPowerState()
        s.rest(0,true)
        s.start(1_900_000,false)
        s.moving(1_903_000)
        assertEquals(1_963_000L,s.deadline)
        assertTrue(s.canHold(1_963_000))
        s.beginHold()
        assertEquals(2_383_000L,s.deadline)
        s.rest(2_383_000,true)
        assertEquals(2_503_000L,s.deadline)
    }
}
''')

print('Applied v0.10.64 operations patch')

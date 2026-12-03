#!/usr/bin/env python3
"""Conservative network-only change on verified v0.10.64. No GPS or schema change."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
pkg=root/'app/src/main/java/com/earthunlock/app'
tests=root/'app/src/test/java/com/earthunlock/app'
def replace(path, old, new):
    s=path.read_text(encoding='utf-8')
    assert s.count(old)==1,(str(path),old)
    path.write_text(s.replace(old,new,1),encoding='utf-8')
def write(path,s):
    assert not path.exists(),path
    path.write_text(s,encoding='utf-8')
# Gate downloads at the actual Activity lifecycle, not merely view visibility.
main=pkg/'MainActivity.kt'
replace(main,'            setTileSource(EarthMapSource.tileSource()); setMultiTouchControls(true)',
    '            setTileSource(EarthMapSource.tileSource()); setMultiTouchControls(true)\n            setUseDataConnection(false) // Wait until the restored viewport is ready and visible.')
replace(main,'        if (::map.isInitialized) map.onResume()',
    '''        if (::map.isInitialized) {
            map.onResume()
            map.setUseDataConnection(true)
            map.invalidate()
        }''')
replace(main,'    override fun onPause() { if (::map.isInitialized) { saveMapViewport(); map.onPause() }; super.onPause() }',
    '''    override fun onPause() {
        if (::map.isInitialized) {
            map.setUseDataConnection(false)
            saveMapViewport()
            map.onPause()
        }
        super.onPause()
    }''')
timeline=pkg/'TimelineActivity.kt'
replace(timeline,'    private lateinit var map: MapView',
    '    private lateinit var map: MapView\n    private var visibleForTiles = false')
replace(timeline,'                map.setUseDataConnection(true)',
    '                map.setUseDataConnection(visibleForTiles)')
replace(timeline,'        super.onResume()\n        if (::map.isInitialized) {',
    '        super.onResume()\n        visibleForTiles = true\n        if (::map.isInitialized) {')
replace(timeline,'    override fun onPause() { if (::map.isInitialized) map.onPause(); super.onPause() }',
    '''    override fun onPause() {
        visibleForTiles = false
        if (::map.isInitialized) {
            map.setUseDataConnection(false)
            map.onPause()
        }
        super.onPause()
    }''')
# Keep the present cache and Mapnik source. Ensure every view uses the same
# stable configured directory without repeatedly probing the filesystem.
mapSource=pkg/'EarthMapSource.kt'
replace(mapSource,'internal object EarthMapSource {\n    @Synchronized fun configure(context: Context) {',
    '''internal object EarthMapSource {
    private var configured = false
    @Synchronized fun configure(context: Context) {
        if (configured) return''')
replace(mapSource,'        }\n    }\n    fun tileSource()',
    '        }\n        configured = true\n    }\n    fun tileSource()')
# Automatic foreground and scheduled jobs share their success window. Manual
# sync always bypasses it; a failed attempt only cools down foreground retries.
write(pkg/'BackupNetworkGate.kt','''package com.earthunlock.app

internal data class BackupScope(val uid: String, val timeline: Boolean)

internal class BackupNetworkGate {
    private var lastAttempt: Pair<BackupScope, Long>? = null
    private var lastSuccess: Pair<BackupScope, Long>? = null

    @Synchronized fun shouldDefer(scope: BackupScope, now: Long): Boolean =
        recent(lastSuccess, scope, now, 6L * 60 * 60 * 1000) ||
            recent(lastAttempt, scope, now, 5L * 60 * 1000)

    @Synchronized fun attempted(scope: BackupScope, now: Long) {
        lastAttempt = scope to now
    }

    @Synchronized fun succeeded(scope: BackupScope, now: Long) {
        lastSuccess = scope to now
    }

    @Synchronized fun clear() {
        lastAttempt = null
        lastSuccess = null
    }

    private fun recent(entry: Pair<BackupScope, Long>?, scope: BackupScope, now: Long, duration: Long): Boolean =
        entry != null && entry.first == scope && now >= entry.second && now - entry.second < duration
}
''')
backup=pkg/'FirebaseBackupManager.kt'
replace(backup,'    private const val MIN_SYNC_INTERVAL_MS = 6 * 60 * 60 * 1000L\n','')
replace(backup,'    @Volatile private var lastSyncAt = 0L','    private val networkGate = BackupNetworkGate()')
for sig in ['    fun setEnabled(context: Context, enabled: Boolean) {','    fun enableTimeline(context: Context): Boolean {','    fun disableTimeline(context: Context) {','    fun deleteCloudBackup(onComplete: (Boolean) -> Unit) {','    fun deleteAccountAndCloudData(context: Context, onComplete: (Boolean, String?) -> Unit) {']:
    replace(backup,sig+'\n        idleCheckpoint = null',sig+'\n        idleCheckpoint = null\n        networkGate.clear()')
replace(backup,'''        val now = SystemClock.elapsedRealtime()
        if (!force && lastSyncAt != 0L && now - lastSyncAt < MIN_SYNC_INTERVAL_MS) {''',
    '''        val existing = try { FirebaseAuth.getInstance().currentUser } catch (error: Exception) {
            onStatus(context.getString(R.string.backup_error, error.localizedMessage ?: error.javaClass.simpleName))
            return
        }
        val scope = BackupScope(existing?.uid ?: "", isTimelineEnabled(context))
        if (!force && networkGate.shouldDefer(scope, SystemClock.elapsedRealtime())) {''')
replace(backup,'        lastSyncAt = now','        networkGate.attempted(scope, SystemClock.elapsedRealtime())')
replace(backup,'syncForUid(context, existingUser.uid, store, onStatus)','syncForUid(context, existingUser.uid, force, onStatus)')
replace(backup,'syncForUid(context, uid, store, onStatus)','syncForUid(context, uid, force, onStatus)')
# Preserve public signature for callers; sync work owns a separate SQLite helper
# so an Activity being destroyed cannot interrupt its backup.
replace(backup,'private fun syncForUid(context: Context, uid: String, store: TrackStore, onStatus: (String) -> Unit)',
    'private fun syncForUid(context: Context, uid: String, force: Boolean, onStatus: (String) -> Unit)')
s=backup.read_text()
assert s.count('lastSyncAt = 0L')==3
backup.write_text(s.replace('                            lastSyncAt = 0L\n','').replace('                        lastSyncAt = 0L\n','').replace('            lastSyncAt = 0L\n',''))
replace(backup,'''        worker.execute {
            try {
                idleCheckpoint = null // Manual/open-app restore always keeps the complete path.
                val full = isTimelineEnabled(context)
                if (!mergeAndUpload(context, uid, store, full, onStatus) && full && canSync(context, uid, true)) {
                    BackupJob.retry(context)
                }
            } finally { busy.set(false) }
        }''','''        val app = context.applicationContext
        worker.execute {
            val full = isTimelineEnabled(app)
            val scope = BackupScope(uid, full)
            networkGate.attempted(scope, SystemClock.elapsedRealtime())
            try {
                TrackStore(app).use { store ->
                    val success = if (!force && full) syncAutomatic(app,uid,store,onStatus)
                    else {
                        idleCheckpoint = null
                        mergeAndUpload(app,uid,store,full,onStatus)
                    }
                    if (success && canSync(app,uid,full)) {
                        networkGate.succeeded(scope,SystemClock.elapsedRealtime())
                    } else if (full && canSync(app,uid,true)) BackupJob.retry(app)
                }
            } catch (error: Exception) {
                android.util.Log.w("MyEarthBackup","localSync=" + error.javaClass.simpleName)
                onStatus(context.getString(R.string.backup_sync_failed))
                if (full && canSync(app,uid,true)) BackupJob.retry(app)
            } finally { busy.set(false) }
        }''')
replace(backup,'''            TrackStore(context).use { store ->
                val before = localState(uid, store)''',
    '''            TrackStore(context).use { store ->
                val scope = BackupScope(uid,true)
                networkGate.attempted(scope,SystemClock.elapsedRealtime())
                val success = syncAutomatic(context,uid,store) {}
                if (success && canSync(context,uid,true))
                    networkGate.succeeded(scope,SystemClock.elapsedRealtime())
                success
            }
        } finally { busy.set(false) }
    }

    private fun syncAutomatic(context: Context, uid: String, store: TrackStore, onStatus: (String) -> Unit): Boolean {
                val before = localState(uid, store)''')
replace(backup,'''                        return@use true''',
    '''                        android.util.Log.i("MyEarthBackup","automatic=unchanged")
                        onStatus(context.getString(R.string.backup_recent))
                        return true''')
replace(backup,'val success = mergeAndUpload(context, uid, store, true, {}, { fullConfirmed = it })',
    'val success = mergeAndUpload(context, uid, store, true, onStatus, { fullConfirmed = it })')
replace(backup,'''                success
            }
        } finally { busy.set(false) }
    }

    private fun localState''',
    '''                return success
    }

    private fun localState''')
# Observability: counts only, no IDs, coordinates or payloads in logs.
replace(backup,'            val cloudCells = snapshot.documents.flatMap',
    '            android.util.Log.i("MyEarthBackup","mapChunksRead=" + snapshot.size())\n            val cloudCells = snapshot.documents.flatMap')
replace(backup,'            for (cells in missingCells.chunked(CHUNK_CELL_COUNT)) {',
    '            android.util.Log.i("MyEarthBackup","mapDeltaChunks=" + ((missingCells.size.toLong()+CHUNK_CELL_COUNT-1)/CHUNK_CELL_COUNT))\n            for (cells in missingCells.chunked(CHUNK_CELL_COUNT)) {')
replace(backup,'        var cursor: DocumentSnapshot? = null',
    '        var cursor: DocumentSnapshot? = null\n        var chunksRead = 0L\n        var deltaChunks = 0L')
replace(backup,'            if (page.isEmpty()) break\n            for (doc in page)',
    '            if (page.isEmpty()) break\n            chunksRead += page.size\n            for (doc in page)')
replace(backup,'            if (missing.isEmpty()) continue\n            val payload',
    '            if (missing.isEmpty()) continue\n            deltaChunks++\n            val payload')
replace(backup,'        if (upper == 0L && cursor == null)',
    '        android.util.Log.i("MyEarthBackup","timelineChunksRead=$chunksRead timelineDeltaChunks=$deltaChunks")\n        if (upper == 0L && cursor == null)')
# Use the same strings, preserve locale of UI callback: applicationContext may
# have system locale rather than wrapped Activity locale. AppLocale wraps it.
replace(backup,'val app = context.applicationContext','val app = AppLocale.wrap(context.applicationContext)')
replace(backup,'        store: TrackStore,\n        force: Boolean = false,','        force: Boolean = false,')
for old,new in [('requestSyncIfEnabled(this, store, true)','requestSyncIfEnabled(this, true)'),('requestSyncIfEnabled(this, store)','requestSyncIfEnabled(this)')]:
    source=main.read_text()
    assert source.count(old)==(2 if 'true' in old else 1)
    main.write_text(source.replace(old,new))
source=backup.read_text()
a=source.index('    private fun syncAutomatic(')
b=source.index('    private fun localState',a)
part=source[a:b].splitlines(keepends=True)
source=source[:a]+''.join(line[8:] if line.startswith('                ') else line for line in part)+source[b:]
backup.write_text(source)
# No version change outside release metadata and prior static checks.
for p in [root/'app/build.gradle.kts',root/'scripts/verify-play-release-policy.py',root/'scripts/verify-v1061-continuity.py']:
    replace(p,'versionCode = 117','versionCode = 118')
    replace(p,'versionName = "0.10.64"','versionName = "0.10.65"')
write(tests/'BackupNetworkGateTest.kt','''package com.earthunlock.app
import org.junit.Assert.*
import org.junit.Test

class BackupNetworkGateTest {
    private val scope = BackupScope("one", true)
    @Test fun initialAndFailedAttemptCooldown() {
        val gate = BackupNetworkGate()
        assertFalse(gate.shouldDefer(scope,0))
        gate.attempted(scope,0)
        assertTrue(gate.shouldDefer(scope,299_999))
        assertFalse(gate.shouldDefer(scope,300_000))
    }
    @Test fun successfulJobSuppressesRedundantForegroundForSixHours() {
        val gate = BackupNetworkGate()
        gate.succeeded(scope,10)
        assertTrue(gate.shouldDefer(scope,21_600_009))
        assertFalse(gate.shouldDefer(scope,21_600_010))
        assertFalse(gate.shouldDefer(scope,9))
    }
    @Test fun noReuseAcrossAccountsOrConsentScopes() {
        val gate=BackupNetworkGate()
        gate.attempted(scope,10); gate.succeeded(scope,10)
        assertFalse(gate.shouldDefer(BackupScope("two",true),11))
        assertFalse(gate.shouldDefer(BackupScope("one",false),11))
        gate.clear()
        assertFalse(gate.shouldDefer(scope,11))
    }
}
''')
write(root/'scripts/verify-v1065-network.py', """from pathlib import Path
p=Path('app/src/main/java/com/earthunlock/app')
main=(p/'MainActivity.kt').read_text()
timeline=(p/'TimelineActivity.kt').read_text()
backup=(p/'FirebaseBackupManager.kt').read_text()
source=(p/'EarthMapSource.kt').read_text()
for text in (main,timeline):
    assert 'map.setUseDataConnection(false)' in text.split('override fun onPause()')[1].split('override fun')[0]
assert 'map.setUseDataConnection(visibleForTiles)' in timeline
assert 'visibleForTiles = false' in timeline.split('override fun onPause()')[1]
assert 'map.setUseDataConnection(true)' in main.split('override fun onResume()')[1].split('override fun onPause()')[0]
assert 'if (!force && full) syncAutomatic' in backup
assert 'networkGate.succeeded(scope,SystemClock.elapsedRealtime())' in backup
assert 'TrackStore(app).use' in backup
assert 'setExpirationOverrideDuration(null)' in source and 'setExpirationExtendedDuration(0L)' in source
assert 'TileSourceFactory.MAPNIK' in source
assert 'networkGate.clear()' in backup
print('PASS: network lifecycle, cache preservation, shared automatic gate and explicit full sync')
""")
print('Applied v0.10.65 network-only patch')

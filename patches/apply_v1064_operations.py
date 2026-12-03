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

# Resume continuity: keep the proven 1/2 minute idle fallback, extend confirmed-trip
# fast grace by only 30s and sample the bounded hold a little more often.
# No cold-start, long-idle, accuracy, reveal radius, schema or permission change.
power=pkg/'TrackingPowerPolicy.kt'
replace(power,'        deadline = now + 60_000L\n        return resumeFast','        deadline = now + 90_000L\n        return resumeFast')
replace(power,'/** Returns true when the seven-second holding request must switch back to fast. */','/** Returns true when the five-second holding request must switch back to fast. */')
service=pkg/'LocationTrackingService.kt'
replace(service,'fast -> 3_000L; precise -> 7_000L; else -> 15_000L','fast -> 3_000L; precise -> 5_000L; else -> 15_000L')
replace(service,'fast -> 1_500L; precise -> 6_000L; else -> 10_000L','fast -> 1_500L; precise -> 4_000L; else -> 10_000L')
# Bounded departure-anchor tolerance follows reported uncertainty, never >8m.
# Both actual points must pass the same precise-fix gate and monotonically advance.
math=pkg/'TrackMath.kt'
replace(math,'    /** Reject time reversals, long gaps, teleport-sized jumps and impossible speeds. */','''    /** A measured parking fix may differ from the last saved fix by normal GPS jitter.
     * A nearby fix does not itself prove movement and contributes no new distance/area. */
    fun isNearbyDepartureAnchor(previous: TrackPoint, parked: TrackPoint): Boolean {
        if (!isValidFix(previous.lat, previous.lon, previous.accuracy, previous.time) ||
            !isValidFix(parked.lat, parked.lon, parked.accuracy, parked.time) ||
            !isNewerFix(previous.time, parked.time)) return false
        val uncertainty = hypot(previous.accuracy.toDouble(), parked.accuracy.toDouble())
        val tolerance = uncertainty.coerceIn(3.0, 8.0)
        return haversineMeters(previous.lat, previous.lon, parked.lat, parked.lon) < tolerance
    }

    /** Reject time reversals, long gaps, teleport-sized jumps and impossible speeds. */''')
storeFile=pkg/'TrackStore.kt'
replace(storeFile,'            require(TrackMath.haversineMeters(previous.lat,previous.lon,point.lat,point.lon) < 3.0)',
    '            require(TrackMath.isNearbyDepartureAnchor(previous,point))')
f=pkg/'PreciseMovementFilter.kt'
replace(f,'    private var stationary: Sample? = null','    private var stationary: Sample? = null\n    private var restCandidate: Sample? = null')
replace(f,'        stationary = null\n        movingUntil = 0','        stationary = null\n        restCandidate = null\n        movingUntil = 0')
replace(f,'''            if (!trustedSpeed(sample)) stationary = sample
            return Result()
        }
        // An observed jump''','''            if (!trustedSpeed(sample)) stationary = sample
            restCandidate = sample.takeIf { trustedStill(it) }
            return Result()
        }
        // Slightly offset parking fixes must be corroborated by another actual
        // low-speed, nearby precise fix. Do not store them or reveal cells here.
        if (trustedStill(sample) && TrackMath.isNearbyDepartureAnchor(a.point,p)) {
            val previousRest = restCandidate
            if (previousRest != null && p.time - previousRest.point.time in 1L..20_000L &&
                distance(previousRest.point,p) <= 4.0) stationary = sample
            restCandidate = sample
            candidate = null
            return Result()
        }
        restCandidate = null
        // An observed jump''')
replace(f,'        if (!coherent(a,b,sample) || (!gap && !plausible(a,b))) return Result()','''        // After a real long stop, test first-leg coherence from the observed
        // parking point when available, not a previous noisy/stale trip point.
        val base = stationary?.takeIf { gap && b.point.time-it.point.time in 1L..20_000L &&
            TrackMath.isNearbyDepartureAnchor(a.point,it.point) } ?: a
        if (!coherent(base,b,sample) || (!gap && !plausible(a,b))) return Result()''')
replace(f,'                distance(last.point,rest.point) < 3.0 &&','                TrackMath.isNearbyDepartureAnchor(last.point,rest.point) &&')
replace(f,'        anchor = points.last(); candidate = null; stationary = null; needsSegment = false','        anchor = points.last(); candidate = null; stationary = null; restCandidate = null; needsSegment = false')
replace(f,'    private fun trustedSpeed(s: Sample): Boolean =','''    private fun trustedStill(s: Sample): Boolean {
        val speed = s.speed ?: return false
        val error = s.speedAccuracy ?: return false
        return speed.isFinite() && error.isFinite() && speed >= 0f &&
            error >= 0f && speed+error <= 0.5f
    }
    private fun trustedSpeed(s: Sample): Boolean =''')
# Bounded non-coordinate diagnostics only on actual stored segments or errors,
# useful to distinguish sampling/quality gaps from explicit session starts.
replace(service,'''                        newSegment = false
                        lastSaved = loc''','''                        if (split) {
                            android.util.Log.i("MyEarthTracking",
                                "segmentStart anchor=$departure gapMs=" +
                                    (previous?.let { point.time-it.time } ?: -1L))
                        }
                        newSegment = false
                        lastSaved = loc''')
replace(service,'                    } catch (_: Exception) { newSegment = true }','''                    } catch (error: Exception) {
                        android.util.Log.w("MyEarthTracking","persistFailed=" + error.javaClass.simpleName)
                        newSegment = true
                    }''')
# Keep the prior power tests aligned to the new confirmed-trip grace only.
testroot=root/'app/src/test/java/com/earthunlock/app'
prev=testroot/'PreciseMovementFilterTest.kt'
replace(prev,'assertFalse(state.due(69_999)); assertTrue(state.due(70_000))','assertFalse(state.due(99_999)); assertTrue(state.due(100_000))')
replace(prev,'assertTrue(state.canHold(70_000)); state.beginHold()','assertTrue(state.canHold(100_000)); state.beginHold()')
replace(prev,'assertFalse(state.hold); assertTrue(state.due(370_000))','assertFalse(state.hold); assertTrue(state.due(400_000))')
replace(prev,'state.start(180_000); state.moving(200_000); assertTrue(state.due(260_000))','state.start(180_000); state.moving(200_000); assertTrue(state.due(290_000))')
replace(root/'scripts/verify-v1061-continuity.py','fast -> 3_000L; precise -> 7_000L; else -> 15_000L','fast -> 3_000L; precise -> 5_000L; else -> 15_000L')
write(testroot/'StopRestartRegressionTest.kt','''package com.earthunlock.app

import org.junit.Assert.*
import org.junit.Test

class StopRestartRegressionTest {
    private fun s(m: Double, sec: Long, acc: Float = 5f, speed: Float? = null, error: Float? = null) =
        PreciseMovementFilter.Sample(TrackPoint(m/111195.0,0.0,acc,1_700_000_000_000L+sec*1000),speed,error)
    private fun trip(): PreciseMovementFilter = PreciseMovementFilter().also {
        assertTrue(it.accept(s(0.0,0)).points.isEmpty())
        assertTrue(it.accept(s(0.0,3)).startsSegment)
        assertTrue(it.accept(s(20.0,9,speed=3f,error=.2f)).moving)
    }
    @Test fun oneMinuteSignalKeepsFastAndDoesNotSplit() {
        val state=RecordingPowerState()
        state.start(0); state.moving(10_000)
        assertFalse(state.due(70_000)); assertFalse(state.due(99_999))
        assertTrue(state.due(100_000)); assertTrue(state.canHold(100_000))
        val f=trip()
        for(i in 1..20) assertTrue(f.accept(s(24.0+if(i%2==0) .2 else 0.0,9L+i*3,speed=.1f,error=.2f)).points.isEmpty())
        val next=s(45.0,72,speed=6f,error=.3f)
        val r=f.accept(next)
        assertTrue(r.moving); assertFalse(r.startsSegment); assertEquals(listOf(next),r.points)
    }
    @Test fun threeAndFiveMinuteParkingRetainRealOffsetAnchor() {
        for(stop in listOf(180L,300L)) {
            val f=trip()
            for(i in 1..(stop/5)) {
                assertTrue(f.accept(s(24.0+if(i%2==0L) .2 else 0.0,9L+i*5,speed=.1f,error=.2f)).points.isEmpty())
            }
            val parked=s(24.1,9+stop+1,speed=.1f,error=.2f)
            assertTrue(f.accept(parked).points.isEmpty())
            val next=s(49.0,9+stop+6,speed=5f,error=.3f)
            val r=f.accept(next)
            assertTrue(r.moving); assertTrue(r.startsSegment); assertTrue(r.departureAnchor)
            assertEquals(listOf(parked,next),r.points)
        }
    }
    @Test fun uncertainSpeedDepartureUsesFirstObservedFix() {
        val f=trip()
        f.accept(s(24.0,290,speed=0f,error=.2f))
        val parked=s(24.2,295,speed=0f,error=.2f)
        assertTrue(f.accept(parked).points.isEmpty())
        val first=s(30.0,300)
        assertTrue(f.accept(first).points.isEmpty())
        val second=s(40.0,305)
        val r=f.accept(second)
        assertTrue(r.departureAnchor); assertEquals(listOf(parked,first,second),r.points)
    }
    @Test fun oneUncorroboratedOffsetOrStaleAnchorMustNotConnect() {
        val f=trip()
        assertTrue(f.accept(s(24.0,295,speed=0f,error=.2f)).points.isEmpty())
        val r=f.accept(s(49.0,300,speed=5f,error=.2f))
        assertTrue(r.startsSegment); assertFalse(r.departureAnchor)
        val stale=trip()
        stale.accept(s(24.0,290,speed=0f,error=.2f))
        stale.accept(s(24.1,295,speed=0f,error=.2f))
        assertFalse(stale.accept(s(49.0,330,speed=5f,error=.2f)).departureAnchor)
    }
    @Test fun standbyDoesNotReuseUnobservedPathAndIdleBudgetUnchanged() {
        val f=trip()
        f.accept(s(24.0,290,speed=0f,error=.2f))
        f.accept(s(24.2,295,speed=0f,error=.2f))
        f.pause()
        val r=f.accept(s(120.0,610,speed=5f,error=.2f))
        assertTrue(r.startsSegment); assertFalse(r.departureAnchor)
        val state=RecordingPowerState()
        state.start(0); assertTrue(state.due(60_000))
        state.moving(10_000); state.beginHold()
        assertEquals(490_000L,state.deadline)
        state.rest(490_000,true); assertEquals(610_000L,state.deadline)
        state.rest(610_000,false); assertEquals(670_000L,state.deadline)
    }
    @Test fun uncertaintyToleranceIsBoundedAndDoesNotRelaxGpsAccuracy() {
        val prev=s(0.0,10).point
        assertTrue(TrackMath.isNearbyDepartureAnchor(prev,s(5.0,12).point))
        assertFalse(TrackMath.isNearbyDepartureAnchor(prev,s(9.0,12,acc=12f).point))
        assertFalse(TrackMath.isNearbyDepartureAnchor(prev,s(2.0,12,acc=15f).point))
        assertFalse(TrackMath.isNearbyDepartureAnchor(prev,s(2.0,9).point))
    }
}
''')
print('Applied v0.10.64 operations and conservative stop/restart patch')

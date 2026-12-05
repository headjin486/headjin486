#!/usr/bin/env python3
"""Preserve observed departure fixes without changing location sampling or network policy."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
pkg=root/'app/src/main/java/com/earthunlock/app'
tests=root/'app/src/test/java/com/earthunlock/app'
def replace(path,old,new):
    s=path.read_text(encoding='utf-8')
    assert s.count(old)==1,(str(path),old)
    path.write_text(s.replace(old,new,1),encoding='utf-8')
f=pkg/'PreciseMovementFilter.kt'
replace(f,'    private var restCandidate: Sample? = null','    private var restCandidate: Sample? = null\n    private var stationaryConfirmed = false')
replace(f,'        restCandidate = null\n        movingUntil = 0','        restCandidate = null\n        stationaryConfirmed = false\n        movingUntil = 0')
replace(f,'''            if (!trustedSpeed(sample)) stationary = sample
            restCandidate = sample.takeIf { trustedStill(it) }''','''            if (!trustedSpeed(sample)) {
                stationaryConfirmed = trustedStill(sample) && restCandidate?.let {
                    p.time - it.point.time in 1L..20_000L && distance(it.point,p) <= 4.0
                } == true
                stationary = sample
            }
            restCandidate = sample.takeIf { trustedStill(it) }''')
replace(f,'''                distance(previousRest.point,p) <= 4.0) stationary = sample''','''                distance(previousRest.point,p) <= 4.0) {
                stationary = sample
                stationaryConfirmed = true
            }''')
replace(f,'''        val base = stationary?.takeIf { gap && b.point.time-it.point.time in 1L..20_000L &&
            TrackMath.isNearbyDepartureAnchor(a.point,it.point) } ?: a
        if (!coherent(base,b,sample) || (!gap && !plausible(a,b))) return Result()''','''        val recentRest = stationary?.takeIf { b.point.time-it.point.time in 1L..20_000L &&
            TrackMath.isNearbyDepartureAnchor(a.point,it.point) }
        val base = if (gap) recentRest ?: a else a
        // A car may turn immediately after a signal or parking stop. The old
        // straight-line progress test can drop the first real fix at that bend.
        // Only allow this alternative after corroborated low-speed parking,
        // with two observed, uncertainty-exceeding legs and no reversal.
        val confirmedBend = stationaryConfirmed && recentRest != null &&
            departureBend(recentRest,b,sample)
        if ((!coherent(base,b,sample) && !confirmedBend) ||
            (!gap && !plausible(a,b))) return Result()''')
replace(f,'    private fun coherent(a: Sample,b: Sample,c: Sample): Boolean {','''    private fun departureBend(a: Sample,b: Sample,c: Sample): Boolean {
        if (trustedStill(b) || trustedStill(c) || !plausible(a,b) || !plausible(b,c) ||
            b.point.time-a.point.time !in 1L..20_000L ||
            c.point.time-b.point.time !in 1L..15_000L) return false
        val first = distance(a.point,b.point)
        val second = distance(b.point,c.point)
        val net = distance(a.point,c.point)
        val firstUncertainty = kotlin.math.hypot(a.point.accuracy.toDouble(),b.point.accuracy.toDouble())
        val secondUncertainty = kotlin.math.hypot(b.point.accuracy.toDouble(),c.point.accuracy.toDouble())
        return first >= max(6.0,firstUncertainty) && second >= max(6.0,secondUncertainty) &&
            net >= max(8.0,(a.point.accuracy+c.point.accuracy).toDouble()) &&
            // Law of cosines: permit normal corners (up to about 100 degrees),
            // not a jump out and back or a stationary zigzag.
            net*net >= first*first + second*second - 0.35*first*second
    }

    private fun coherent(a: Sample,b: Sample,c: Sample): Boolean {''')
replace(f,'        anchor = points.last(); candidate = null; stationary = null; restCandidate = null; needsSegment = false','        anchor = points.last(); candidate = null; stationary = null; restCandidate = null; stationaryConfirmed = false; needsSegment = false')
# Defer precision renewal/fast switch until all actual precise fixes in the
# delivered callback are handled, not while walking its location list.
s=pkg/'LocationTrackingService.kt'
replace(s,'    private var requestGeneration = 0','''    private var requestGeneration = 0
    private var processingPreciseBatch = false
    private var deferredFastRequest = false
    private var deferredPowerSchedule = false''')
replace(s,'''                    requestLocationMode()
                }
                schedulePowerCheck()
            }
            if (result.points.isNotEmpty()) persist(result)''','''                    if (processingPreciseBatch) deferredFastRequest = true else requestLocationMode()
                }
                if (processingPreciseBatch) deferredPowerSchedule = true else schedulePowerCheck()
            }
            if (result.points.isNotEmpty()) persist(result)''')
replace(s,'''        // Even poor or missing precise fixes cannot keep GPS running indefinitely.
        checkPowerDeadline()
    }''','''        // Even poor or missing precise fixes cannot keep GPS running indefinitely.
        if (!processingPreciseBatch) checkPowerDeadline()
    }

    private fun receiveBatch(locations: List<android.location.Location>, generation: Int) {
        // Standby fixes are wake hints only, and must not be interpreted as
        // precise after the first one changes the request generation.
        if (power.standby || locations.size <= 1) {
            locations.forEach { receiveFix(it,generation) }
            return
        }
        if (stopping.get() || generation != requestGeneration) return
        processingPreciseBatch = true
        try {
            locations.forEach { receiveFix(it,generation) }
        } finally {
            processingPreciseBatch = false
            val fast = deferredFastRequest
            val schedule = deferredPowerSchedule
            deferredFastRequest = false
            deferredPowerSchedule = false
            if (!stopping.get() && generation == requestGeneration) {
                if (fast) requestLocationMode()
                if (schedule) schedulePowerCheck()
                checkPowerDeadline()
            }
        }
    }''')
replace(s,'                result.locations.forEach { receiveFix(it,generation) }','                receiveBatch(result.locations,generation)')
# Same package/application ID, SDK, schema, and all prior network changes.
g=root/'app/build.gradle.kts'
replace(g,'versionCode = 118','versionCode = 119')
replace(g,'versionName = "0.10.65"','versionName = "0.10.66"')
for name in ('verify-v1061-continuity.py','verify-play-release-policy.py'):
    p=root/'scripts'/name
    replace(p,'versionCode = 118','versionCode = 119')
    replace(p,'versionName = "0.10.65"','versionName = "0.10.66"')
p=tests/'DepartureCornerRegressionTest.kt'
assert not p.exists()
p.write_text('''package com.earthunlock.app

import org.junit.Assert.*
import org.junit.Test

class DepartureCornerRegressionTest {
    private fun s(x: Double,y: Double,sec: Long,speed: Float?=null,error: Float?=null,acc: Float=5f) =
        PreciseMovementFilter.Sample(TrackPoint(y/111195.0,x/111195.0,acc,1_700_000_000_000L+sec*1000),speed,error)
    private fun trip() = PreciseMovementFilter().also {
        assertTrue(it.accept(s(0.0,0.0,0)).points.isEmpty())
        assertTrue(it.accept(s(0.0,0.0,3)).startsSegment)
        assertTrue(it.accept(s(0.0,20.0,9,3f,.2f)).moving)
    }
    private fun parked(f: PreciseMovementFilter,stop: Long): PreciseMovementFilter.Sample {
        f.accept(s(0.0,20.1,9+stop-5,0f,.2f))
        val rest=s(0.0,20.2,9+stop,0f,.2f)
        assertTrue(f.accept(rest).points.isEmpty())
        return rest
    }
    @Test fun rightAngleDepartureKeepsFirstFixAtAllShortStopBoundaries() {
        for (stop in listOf(30L,60L,90L,110L,120L,125L,180L,300L)) {
            val f=trip()
            val rest=parked(f,stop)
            val first=s(0.0,30.2,9+stop+5)
            val turn=s(10.0,30.2,9+stop+10)
            assertTrue(f.accept(first).points.isEmpty())
            val r=f.accept(turn)
            assertTrue("stop=$stop",r.moving)
            assertEquals("stop=$stop",stop+10>120,r.startsSegment)
            assertEquals(if(r.startsSegment) listOf(rest,first,turn) else listOf(first,turn),r.points)
            assertEquals(r.startsSegment,r.departureAnchor)
        }
    }
    @Test fun jumpBackAndUncertainCornerRemainRejected() {
        val f=trip(); parked(f,120)
        assertTrue(f.accept(s(0.0,30.2,134)).points.isEmpty())
        assertTrue(f.accept(s(0.0,20.2,139)).points.isEmpty())
        val noisy=trip(); parked(noisy,120)
        assertTrue(noisy.accept(s(0.0,30.2,134,acc=12f)).points.isEmpty())
        assertTrue(noisy.accept(s(10.0,30.2,139,acc=12f)).points.isEmpty())
    }
    @Test fun noFreshCorroboratedParkingOrManualPauseDoesNotInventACorner() {
        val f=trip(); parked(f,120); f.pause()
        assertTrue(f.accept(s(0.0,30.2,134)).points.isEmpty())
        assertTrue(f.accept(s(10.0,30.2,139)).points.isEmpty())
        val stale=trip(); parked(stale,120)
        assertTrue(stale.accept(s(0.0,30.2,155)).points.isEmpty())
        assertTrue(stale.accept(s(10.0,30.2,160)).points.isEmpty())
    }
    @Test fun outputNeverContainsRejectedAccuracyOrRepeatedTime() {
        val f=trip(); parked(f,120)
        assertTrue(f.accept(s(0.0,29.0,132,acc=13f)).points.isEmpty())
        val first=s(0.0,30.2,134)
        assertTrue(f.accept(first).points.isEmpty())
        assertTrue(f.accept(first).points.isEmpty())
        val turn=s(10.0,30.2,139)
        assertEquals(listOf(s(0.0,20.2,129,0f,.2f),first,turn),f.accept(turn).points)
    }
}
''',encoding='utf-8')


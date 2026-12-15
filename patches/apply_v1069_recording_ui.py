#!/usr/bin/env python3
"""69 approved UI/recording increment, applied after exact 68 reconstruction."""
from pathlib import Path
import sys, hashlib
base=Path(sys.argv[1])/"app/src/main"
pkg=base/"java/com/earthunlock/app"
def edit(name, fn):
    p=pkg/name
    s=p.read_text(encoding="utf-8")
    p.write_text(fn(s),encoding="utf-8")
def once(s,a,b):
    assert s.count(a)==1, a
    return s.replace(a,b,1)
def between(s,a,b,replacement):
    i=s.index(a); j=s.index(b,i)
    return s[:i]+replacement+s[j:]
def protected():
    return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.rglob("*") if p.is_file()
        and p.name in {"TrackStore.kt","TrackMath.kt","TrackingPowerPolicy.kt","LocationTrackingService.kt","FirebaseBackupManager.kt","BackupJob.kt","FogContours.kt","AndroidManifest.xml","PrivacyPolicyActivity.kt"}}
before=protected()
edit("LaunchIntro.kt",lambda s:once(s,"HOLD_MS = 1050L","HOLD_MS = 1300L"))
edit("FogOverlay.kt",lambda s:once(s,"Color.argb(225, 224, 237, 247)","Color.argb(225, 34, 54, 80)"))
def route(s):
    s=once(s,"private val density: Float)","private val density: Float, private val dateFog: Boolean = true)")
    s=once(s,"Color.argb(168, 224, 228, 222)","Color.argb(195, 34, 54, 80)")
    s=once(s,"        val saved = canvas.saveLayer(0f, 0f, w, h, null)\n        canvas.drawRect(0f, 0f, w, h, dim)\n        canvas.drawPath(path, erase)\n        canvas.restoreToCount(saved)","        if (dateFog) {\n            val saved = canvas.saveLayer(0f, 0f, w, h, null)\n            canvas.drawRect(0f, 0f, w, h, dim)\n            canvas.drawPath(path, erase)\n            canvas.restoreToCount(saved)\n        }")
    return s
edit("TimelineRouteOverlay.kt",route)
(pkg/"StatusStrip.kt").write_text("""package com.earthunlock.app
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.drawable.Drawable

/** Draw only behind the status/cutout inset; the app content remains light. */
internal class StatusStrip(private val content: Int) : Drawable() {
    private val paint = Paint()
    var topInset = 0
        set(value) { if (field != value) { field = value; invalidateSelf() } }
    override fun draw(canvas: Canvas) {
        paint.color = content
        canvas.drawRect(bounds, paint)
        paint.color = Color.rgb(9, 25, 48)
        canvas.drawRect(bounds.left.toFloat(), bounds.top.toFloat(), bounds.right.toFloat(),
            (bounds.top + topInset).coerceAtMost(bounds.bottom).toFloat(), paint)
    }
    override fun setAlpha(alpha: Int) {}
    override fun setColorFilter(colorFilter: ColorFilter?) {}
    @Deprecated("Deprecated in Android")
    override fun getOpacity(): Int = PixelFormat.OPAQUE
}
""",encoding="utf-8")
def main(s):
    s=once(s,"    private lateinit var currentMarker: Marker","""    private lateinit var currentMarker: Marker
    private lateinit var todayRoute: TimelineRouteOverlay
    private var routeVisible = false
    private var routeReadPending = false
    private var routeReadAgain = false
    private var routeReadGeneration = 0
    private var routeScreenVisible = false
    private var lastRouteRefresh = 0L
    private var restoreAttempted = false""")
    s=once(s,"        val root = FrameLayout(this).apply { setBackgroundColor(navy) }","""        val strip = StatusStrip(navy)
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = false
            isAppearanceLightNavigationBars = true
        }
        val root = FrameLayout(this).apply { background = strip }""")
    s=once(s,"            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)","            strip.topInset = bars.top\n            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)")
    # Keep original 100dp right column height: 32+32+32+2*2=100.
    s=once(s,"        recordToolsColumn.addView(timelineButton, LinearLayout.LayoutParams(-1, dp(48)))\n        recordToolsColumn.addView(recordActionButton, LinearLayout.LayoutParams(-1, dp(48)).apply {\n            topMargin = dp(4)\n        })","""        routeVisible = getSharedPreferences("app_settings", MODE_PRIVATE).getBoolean("today_route_visible", false)
        val routeToggle = android.widget.Switch(this).apply {
            text = getString(R.string.design_route_toggle)
            textSize = 11f
            setTextColor(Color.rgb(13, 35, 56))
            isChecked = routeVisible
            maxLines = 1
            contentDescription = getString(R.string.design_route_toggle)
            setOnCheckedChangeListener { _, checked ->
                routeVisible = checked
                getSharedPreferences("app_settings", MODE_PRIVATE).edit().putBoolean("today_route_visible", checked).apply()
                routeReadGeneration++
                if (::todayRoute.isInitialized) {
                    todayRoute.segments = emptyList()
                    map.invalidate()
                    if (checked) refreshTodayRoute()
                }
            }
        }
        timelineButton.textSize = 11f
        timelineButton.minimumHeight = 0
        timelineButton.minHeight = 0
        recordActionButton.minimumHeight = 0
        recordActionButton.minHeight = 0
        recordToolsColumn.addView(routeToggle, LinearLayout.LayoutParams(-1, dp(32)))
        recordToolsColumn.addView(timelineButton, LinearLayout.LayoutParams(-1, dp(32)).apply { topMargin = dp(2) })
        recordToolsColumn.addView(recordActionButton, LinearLayout.LayoutParams(-1, dp(32)).apply { topMargin = dp(2) })
""")
    # Preserve minimum 48dp controls by allocating route row in existing left-hand
    # space instead of shrinking touch targets: switch to full-height side control.
    # The original column remains 100dp. The toggle above is replaced below.
    start=s.index("        recordToolsColumn.addView(routeToggle")
    end=s.index("        // On wide screens",start)
    s=s[:start]+"""        // Retain both existing 48dp actions. The route switch occupies a
        // compact row of the statistics column; no third full-height button.
        timelineButton.minimumHeight = dp(48)
        recordActionButton.minimumHeight = dp(48)
        recordToolsColumn.addView(timelineButton, LinearLayout.LayoutParams(-1, dp(48)))
        recordToolsColumn.addView(recordActionButton, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(4) })
        // Put the route switch beside the status on the final line. Its touch
        // target is expanded by the enclosing row where space permits.
        metricsColumn.removeView(trackingStatusText)
        val statusRow = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        statusRow.addView(trackingStatusText, LinearLayout.LayoutParams(0, -2, 1f))
        routeToggle.text = ""
        routeToggle.contentDescription = getString(R.string.design_route_toggle)
        statusRow.addView(routeToggle, LinearLayout.LayoutParams(-2, -2))
        metricsColumn.addView(statusRow, LinearLayout.LayoutParams(-1, -2))
"""+s[end:]
    # Keep visible label for the new control by using the left title row.
    s=once(s,'        routeToggle.text = ""','        routeToggle.text = getString(R.string.design_route_short)')
    s=once(s,"        map.overlays.add(fog); map.overlays.add(currentMarker)","""        todayRoute = TimelineRouteOverlay(resources.displayMetrics.density, dateFog = false)
        map.overlays.add(fog); map.overlays.add(todayRoute); map.overlays.add(currentMarker)""")
    s=once(s,"                lastLiveFogRefreshAt = now\n                refreshFog()","                lastLiveFogRefreshAt = now\n                refreshFog()\n                if (now - lastRouteRefresh >= 10_000L) refreshTodayRoute()")
    s=once(s,"    private fun refreshFog() {","""    /** Read existing daily segments only while visible and enabled; no GPS or network requests. */
    private fun refreshTodayRoute() {
        if (!routeVisible || !routeScreenVisible || !::todayRoute.isInitialized || activityShuttingDown.get()) return
        if (routeReadPending) { routeReadAgain = true; return }
        routeReadPending = true
        lastRouteRefresh = android.os.SystemClock.elapsedRealtime()
        val generation = routeReadGeneration
        val zone = java.time.ZoneId.systemDefault()
        val date = java.time.LocalDate.now(zone)
        try {
            refreshExecutor.execute {
                val segments = runCatching { store.timelineDay(date, zone).segments }.getOrNull()
                runOnUiThread {
                    routeReadPending = false
                    if (!activityShuttingDown.get() && routeScreenVisible && routeVisible &&
                        generation == routeReadGeneration && segments != null) {
                        todayRoute.segments = segments
                        map.invalidate()
                    }
                    if (routeReadAgain) { routeReadAgain = false; refreshTodayRoute() }
                }
            }
        } catch (_: java.util.concurrent.RejectedExecutionException) { routeReadPending = false }
    }

    private fun refreshFog() {""")
    s=once(s,"        super.onResume()\n        if (FirebaseBackupManager","""        super.onResume()
        routeScreenVisible = true
        refreshTodayRoute()
        // A missed boot broadcast or OEM interruption can recover when the
        // app becomes visible, but never revive a manually stopped session.
        if (!restoreAttempted && !LocationTrackingService.isRunning && RecordingResume.eligible(this)) {
            restoreAttempted = true
            try {
                ContextCompat.startForegroundService(this,
                    Intent(this, LocationTrackingService::class.java).setAction(LocationTrackingService.ACTION_RESTORE))
            } catch (_: RuntimeException) { RecordingResume.remindIfNeeded(this) }
        }
        if (FirebaseBackupManager""")
    s=once(s,"    override fun onPause() {\n        if (::map.isInitialized)","    override fun onPause() {\n        routeScreenVisible = false\n        routeReadGeneration++\n        restoreAttempted = false\n        if (::map.isInitialized)")
    return s
edit("MainActivity.kt",main)
def timeline(s):
    for decl in ["    private var listMode = false\n","    private lateinit var pointsText: TextView\n","    private lateinit var durationText: TextView\n","    private lateinit var recentRecords: LinearLayout\n",'        listMode = savedInstanceState?.getBoolean("listMode") ?: false\n','        outState.putBoolean("listMode", listMode)\n','        renderRecentRecords()\n','        recentRecords = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }\n        body.addView(recentRecords, widthHeight(-1, -2))\n','        pointsText.text = getString(R.string.design_points, "—")\n        durationText.text = getString(R.string.design_duration, "—")\n']:
        s=once(s,decl,"")
    s=between(s,"        pointsText = label(","        // Use the actual laid-out window","")
    s=between(s,"        pointsText.text = getString(R.string.design_points,","        distanceText.text = summary","")
    s=once(s,"        if (listMode) {\n            renderHistoryList()\n            return\n        }\n","")
    s=between(s,"        tab(R.string.design_calendar,","    private fun load()",'''        tab(R.string.design_calendar, !todayMode) {
            if (todayMode) {
                todayMode = false
                renderCalendar(); load()
            }
        }
    }

''')
    s=once(s,"            isAppearanceLightStatusBars = true; isAppearanceLightNavigationBars = true","            isAppearanceLightStatusBars = false; isAppearanceLightNavigationBars = true")
    s=once(s,"        val root = LinearLayout(this).apply {\n            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; setBackgroundColor(white)\n        }","""        val strip = StatusStrip(white)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; background = strip
        }""")
    s=once(s,"            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)","            strip.topInset = bars.top\n            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)")
    s=once(s,"TimelineViewportScroll(this, dp(156), compactWide)","TimelineViewportScroll(this, dp(220), true)")
    s=once(s,"            scroll.fitMap = compactWide\n            scroll.minimumMap = dp(156)","            scroll.fitMap = true\n            scroll.minimumMap = dp(220)")
    s=between(s,"            if (!compactWide) mapFrame.layoutParams","            renderCalendar()","")
    s=once(s,"        val mapHeight = (resources.configuration.screenHeightDp * 0.36f).toInt().coerceIn(254, 288)","        val mapHeight = 220")
    s=once(s,"        val cellHeight = if (compactWide) dp(42) else dp(48).coerceAtLeast((dp(48) * resources.configuration.fontScale).toInt())","        val cellHeight = dp(40).coerceAtLeast((dp(40) * resources.configuration.fontScale).toInt())")
    s=once(s,"        val valueHeight = dp(19).coerceAtLeast((dp(19) * resources.configuration.fontScale).toInt())","        val valueHeight = dp(16).coerceAtLeast((dp(16) * resources.configuration.fontScale).toInt())")
    return s
edit("TimelineActivity.kt",timeline)
for folder, label, short in [("values","Today's route","Route"),("values-ko","오늘 이동 경로","경로"),("values-ja","今日の移動経路","経路")]:
    p=base/"res"/folder/"strings.xml"
    s=p.read_text(encoding="utf-8")
    s=once(s,"</resources>",f'    <string name="design_route_toggle">{label}</string>\n    <string name="design_route_short">{short}</string>\n</resources>')
    p.write_text(s,encoding="utf-8")
assert protected()==before
print("69 UI: status strip, 1.5s intro, contrast, opt-in route overlay, expanded two-tab timeline, foreground recording recovery.")

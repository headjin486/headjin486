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
    # Keep both existing 48dp actions and use the area-label row for the switch.
    start=s.index("        routeVisible = getSharedPreferences")
    end=s.index("        // On wide screens",start)
    block=s[start:end]
    block=block[:block.index("        timelineButton.textSize")]
    block=block.replace("text = getString(R.string.design_route_toggle)","text = getString(R.string.design_route_short)")
    block+="""
        val areaLabel = metricsColumn.getChildAt(0)
        metricsColumn.removeViewAt(0)
        val areaHeader = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        areaHeader.addView(areaLabel, LinearLayout.LayoutParams(0, -2, 1f))
        areaHeader.addView(routeToggle, LinearLayout.LayoutParams(-2, dp(32)))
        metricsColumn.addView(areaHeader, 0, LinearLayout.LayoutParams(-1, dp(32)))
        countText.layoutParams = countText.layoutParams.apply { height = dp(34) }
        recordToolsColumn.addView(timelineButton, LinearLayout.LayoutParams(-1, dp(48)))
        recordToolsColumn.addView(recordActionButton, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(4) })
"""
    s=s[:start]+block+s[end:]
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
        if (!restoreAttempted && startRequestedAt == 0L && !LocationTrackingService.isRunning && RecordingResume.eligible(this)) {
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
for folder, label, short in [("values","Today route","Route"),("values-ko","오늘 이동 경로","오늘 경로"),("values-ja","今日の移動経路","経路")]:
    p=base/"res"/folder/"strings.xml"
    s=p.read_text(encoding="utf-8")
    s=once(s,"</resources>",f'    <string name="design_route_toggle">{label}</string>\n    <string name="design_route_short">{short}</string>\n</resources>')
    p.write_text(s,encoding="utf-8")

# Unified recording permission path. Consent is explicit and existing users'
# disabled/stopped choices are preserved. Optional Google account/backup
# remain separate user-authorized choices using the existing controls.
def setup_main(s):
    s=once(s,"    private var firstRunPending = false","""    private var firstRunPending = false
    private val recommendedLocationCode = 103
    private val recommendedNotificationCode = 104
    private var recommendedInProgress = false
    private var recommendedReturningFromSettings = false""")
    s=once(s,"            onFinish = {","            onRecommended = { beginRecommendedRecordingSetup() },\n            onFinish = {")
    s=once(s,"    private fun requestSetupLocation() {","""    private fun beginRecommendedRecordingSetup() {
        if (recommendedInProgress || isFinishing || isDestroyed) return
        BrandDialog.Builder(this)
            .setTitle(R.string.design_setup_title)
            .setHeaderIcon(R.drawable.ic_brand_location)
            .setMessage(getString(R.string.location_disclosure_body) + "\\n\\n" +
                getString(R.string.resume_disclosure) + "\\n\\n" + getString(R.string.design_setup_explain))
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(R.string.design_setup_accept) { _, _ ->
                val saved = getSharedPreferences("my_earth_privacy", MODE_PRIVATE).edit()
                    .putBoolean("location_disclosure_accepted_v1", true).commit()
                if (saved && RecordingResume.setEnabled(this, true)) {
                    recommendedInProgress = true
                    advanceRecommendedRecordingSetup()
                }
            }.show()
    }

    private fun advanceRecommendedRecordingSetup() {
        if (!recommendedInProgress || isFinishing || isDestroyed) return
        if (!RecordingResume.fineLocation(this)) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.ACCESS_COARSE_LOCATION), recommendedLocationCode)
            return
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), recommendedNotificationCode)
            return
        }
        if (!RecordingResume.backgroundLocation(this) || !RecordingResume.notificationsVisible(this) ||
            !RecordingResume.locationEnabled(this)) {
            val label = if (Build.VERSION.SDK_INT >= 30) packageManager.backgroundPermissionOptionLabel.toString()
                else getString(R.string.resume_allow_always)
            BrandDialog.Builder(this)
                .setTitle(R.string.resume_title)
                .setMessage(getString(R.string.resume_permission_instructions, label))
                .setNegativeButton(android.R.string.cancel) { _, _ -> abandonRecommendedSetup() }
                .setPositiveButton(R.string.resume_settings) { _, _ ->
                    recommendedReturningFromSettings = true
                    openAppSettings()
                }
                .setOnCancelListener { abandonRecommendedSetup() }
                .show()
            return
        }
        finishRecommendedSetup()
    }

    private fun abandonRecommendedSetup() {
        recommendedInProgress = false
        recommendedReturningFromSettings = false
        refreshFirstRunSetup()
    }

    private fun finishRecommendedSetup() {
        if (!recommendedInProgress || !locationDisclosureAccepted() ||
            !RecordingResume.enabled(this) || !RecordingResume.fineLocation(this) ||
            !RecordingResume.backgroundLocation(this) || !RecordingResume.notificationsVisible(this) ||
            !RecordingResume.locationEnabled(this)) return
        abandonRecommendedSetup()
        // The explicit consent button says recording starts now and resumes
        // after reboot. Do not start from a passive permission grant.
        if (!LocationTrackingService.isRunning) startLocationTrackingService()
        refreshFirstRunSetup()
        // Optional account and backup are the next step of the same guided
        // setup, not a condition for local recording.
        if (firstRunPending && setupPanel != null) {
            if (googleConnected()) {
                if (!FirebaseBackupManager.isEnabled(this)) confirmCloudBackupOptIn()
            } else {
                BrandDialog.Builder(this)
                    .setTitle(R.string.setup_google)
                    .setHeaderIcon(R.drawable.ic_brand_cloud)
                    .setMessage(R.string.design_setup_account_optional)
                    .setNegativeButton(R.string.design_setup_later, null)
                    .setPositiveButton(R.string.setup_google) { _, _ ->
                        startGoogleRecoveryFlow(restoreExisting = true)
                    }.show()
            }
        }
    }

    private fun requestSetupLocation() {""")
    s=once(s,"        if (requestCode == resumeNotificationRequestCode) {","""        if (requestCode == recommendedLocationCode) {
            if (RecordingResume.fineLocation(this)) advanceRecommendedRecordingSetup()
            else abandonRecommendedSetup()
            return
        }
        if (requestCode == recommendedNotificationCode) {
            if (RecordingResume.notificationsVisible(this)) advanceRecommendedRecordingSetup()
            else abandonRecommendedSetup()
            return
        }
        if (requestCode == resumeNotificationRequestCode) {""")
    s=once(s,"        routeScreenVisible = true\n        refreshTodayRoute()","""        routeScreenVisible = true
        if (recommendedReturningFromSettings) {
            recommendedReturningFromSettings = false
            if (RecordingResume.backgroundLocation(this) && RecordingResume.notificationsVisible(this) &&
                RecordingResume.fineLocation(this) && RecordingResume.locationEnabled(this)) finishRecommendedSetup()
            else abandonRecommendedSetup()
        }
        refreshTodayRoute()""")
    # Existing users can opt in without redoing the initial setup; never silently
    # enable automatic recording for an existing user who chose not to.
    s=once(s,"        dialog.show()\n    }\n\n    private fun showAccountAndBackup()", """        BrandUi.append(recording, BrandUi.button(this, getString(R.string.design_setup_title),
            primary = true, iconId = R.drawable.ic_brand_record).apply {
            setOnClickListener { dialog.dismiss(); beginRecommendedRecordingSetup() }
        }, 9)
        dialog.show()
    }

    private fun showAccountAndBackup()""")
    return s
edit("MainActivity.kt",setup_main)
def setup_panel(s):
    s=once(s,"    onFinish: () -> Unit","    onRecommended: () -> Unit,\n    onFinish: () -> Unit")
    s=once(s,"        footer.addView(actionButton(context.getString(R.string.setup_finish), true, onFinish),\n            LayoutParams(-1, dp(52)))","""        footer.addView(actionButton(context.getString(R.string.design_setup_title), true, onRecommended),
            LayoutParams(-1, dp(52)))
        footer.addView(actionButton(context.getString(R.string.setup_finish), false, onFinish),
            LayoutParams(-1, dp(48)).apply { topMargin = dp(8) })""")
    for old,new in [
        ("Color.rgb(13, 25, 38)","Color.rgb(9, 25, 48)"),
        ("Color.rgb(27, 45, 58)","Color.rgb(231, 241, 249)"),
        ("Color.rgb(177, 235, 111)","Color.rgb(99, 181, 255)"),
        ("Color.rgb(54, 77, 92)","Color.rgb(194, 214, 232)"),
        ("text.addView(label(context.getString(title), 15f, white, true))","text.addView(label(context.getString(title), 15f, navy, true))"),
        ("text.addView(label(context.getString(description), 12f, muted)","text.addView(label(context.getString(description), 12f, Color.rgb(48, 69, 92))"),
        ('val status = label("", 12f, muted, true)','val status = label("", 12f, navy, true)'),
        ("step.status.setTextColor(if (done) lime else muted)","step.status.setTextColor(if (done) Color.rgb(0, 94, 164) else navy)"),
        ("setTextColor(if (primary) navy else white)","setTextColor(Color.WHITE)"),
        ("val fill = if (primary) lime else Color.rgb(42, 66, 79)","val fill = if (primary) Color.rgb(0, 94, 164) else Color.rgb(42, 66, 79)"),
    ]:
        s=once(s,old,new)
    return s
edit("FirstRunSetupPanel.kt",setup_panel)
labels=[
    ("values","Recommended recording setup","Agree and start recording","This choice starts recording and enables automatic restart after reboot once required permissions are granted. Google sign-in and cloud backup remain optional and require their own confirmation.","Connect a Google account to protect your footsteps if you change devices. You can record locally without an account. Backup requires separate confirmation.","Not now","You can skip optional settings. Recording begins only when you agree to recommended setup or choose Start recording."),
    ("values-ko","권한 및 추천 설정 시작","동의하고 기록 시작","이 선택은 필요한 권한이 허용되면 기록을 시작하고 재부팅 후 자동 재개를 설정합니다. Google 계정 로그인과 클라우드 백업은 선택 사항이며 별도로 확인합니다.","기기를 변경해도 발자취를 보관할 수 있도록 Google 계정을 연결할 수 있습니다. 계정 없이도 기기에 기록할 수 있으며 백업은 별도 동의가 필요합니다.","나중에","선택 설정은 나중에 할 수 있어요. 추천 설정에 동의하거나 기록 시작을 눌러야 기록이 시작됩니다."),
    ("values-ja","権限と推奨設定を開始","同意して記録開始","必要な権限を許可すると記録を開始し、再起動後の自動再開を設定します。Google ログインとクラウドバックアップは任意で、別途確認が必要です。","機種変更時に足跡を保護するため Google アカウントを接続できます。アカウントなしでも端末に記録でき、バックアップには別途同意が必要です。","後で","任意の設定は後で行えます。推奨設定に同意するか記録開始を選ぶと記録が始まります。")
]
for folder,title,accept,explain,account,later,skip in labels:
    p=base/"res"/folder/"strings.xml"
    s=p.read_text(encoding="utf-8")
    s=once(s,"</resources>",f'    <string name="design_setup_title">{title}</string>\n    <string name="design_setup_accept">{accept}</string>\n    <string name="design_setup_explain">{explain}</string>\n</resources>')
    # Optional account step follows recording setup, with its own approval.
    s=once(s,"</resources>",f'    <string name="design_setup_account_optional">{account}</string>\n    <string name="design_setup_later">{later}</string>\n</resources>')
    # Delete unused 68-only UI labels, not persisted recording data.
    import re
    s,n=re.subn(r'(?m)(<string name="setup_skip_note">).*?(</string>)',lambda m:m.group(1)+skip+m.group(2),s)
    assert n==1
    s=re.sub(r'(?m)^    <string name="design_(?:list|points|duration|recent|all)">.*?</string>\n','',s)
    p.write_text(s,encoding="utf-8")
assert protected()==before
print("69 UI: status strip, 1.5s intro, contrast, opt-in route overlay, expanded two-tab timeline, foreground recording recovery.")

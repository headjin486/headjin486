#!/usr/bin/env python3
"""Draft 0.10.68 visual-only increment: automatic intro and light dashboard/menu.
Apply after apply_v1067_icon.py. Deliberately does not bump release version.
"""
from pathlib import Path
import hashlib
import shutil
import sys
from PIL import Image

root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
pkg = base / "java/com/earthunlock/app"
allowed = {
    "java/com/earthunlock/app/MainActivity.kt",
    "AndroidManifest.xml",
    "res/values/intro_starting_theme.xml",
    "res/values-v31/intro_starting_theme.xml",
    "res/drawable/intro_transparent_icon.xml",
    "java/com/earthunlock/app/BrandDialog.kt",
    "java/com/earthunlock/app/LaunchIntro.kt",
    "java/com/earthunlock/app/TimelineActivity.kt",
    "java/com/earthunlock/app/TimelineRouteOverlay.kt",
    "java/com/earthunlock/app/FogOverlay.kt",
    "res/drawable-nodpi/my_earth_launch_artwork.webp",
    *("res/" + d + "/strings.xml" for d in ("values", "values-ko", "values-ja")),
}
def protected():
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()
# Approved 5-1 art is a packaged asset, never a network download or vector fallback.
art = Path(__file__).resolve().parent.parent / "assets/my_earth_launch_artwork.webp"
assert art.is_file(), "Missing 5-1 launch art; do not build a substitute"
with Image.open(art) as image:
    assert image.format == "WEBP" and image.width >= 900 and image.height >= 1500
assert art.stat().st_size <= 256 * 1024
dest = base / "res/drawable-nodpi/my_earth_launch_artwork.webp"
dest.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(art, dest)

def once(s, old, new):
    assert s.count(old) == 1, "Expected one source anchor: " + old[:120]
    return s.replace(old, new, 1)

def section(s, start, end, transform):
    a = s.index(start)
    b = s.index(end, a)
    return s[:a] + transform(s[a:b]) + s[b:]

def palette(s, pairs):
    for old, new in pairs:
        s = s.replace(old, new)
    return s

main = pkg / "MainActivity.kt"
s = main.read_text(encoding="utf-8")
# Delay only the launch-time presentation of existing setup prompts; their
# consent, callbacks and persistence are unchanged.
old = """        if (!languageSaved) {
            showLanguageDialog(firstLaunch = true)
        } else if (savedNickname().isBlank()) {
            showNicknameDialog(required = true)
        } else {
            maybeShowFirstRunSetup()
        }"""
new = """        val showExistingSetup: () -> Unit = {
            if (!isFinishing && !isDestroyed) {
                if (!languageSaved) {
                    showLanguageDialog(firstLaunch = true)
                } else if (savedNickname().isBlank()) {
                    showNicknameDialog(required = true)
                } else {
                    maybeShowFirstRunSetup()
                }
            }
        }
        if (savedInstanceState == null) {
            LaunchIntro.present(this, root, showExistingSetup)
        } else {
            showExistingSetup()
        }"""
s = once(s, old, new)
# Change only display construction and presentation helpers, never map/recording logic.
s = once(s, "val navy = Color.rgb(13, 25, 38)", "val navy = Color.rgb(246, 250, 253)")
s = once(s, "val lime = Color.rgb(177, 235, 111)", "val lime = Color.rgb(0, 111, 116)")
s = section(s, "val headerCard = LinearLayout(this)", "map = MapView(this)", lambda x: palette(x, [
    ("Color.argb(244, 13, 25, 38)", "Color.argb(250, 255, 255, 255)"),
    ("Color.rgb(48, 64, 78)", "Color.rgb(214, 226, 235)"),
    ("setTextColor(Color.WHITE)", "setTextColor(Color.rgb(13, 35, 56))"),
    ("Color.rgb(204, 221, 227)", "Color.rgb(71, 92, 111)"),
]))
s = section(s, "val panel = LinearLayout(this)", "setContentView(root)", lambda x: palette(x, [
    ("Color.argb(248, 15, 29, 43)", "Color.argb(250, 255, 255, 255)"),
    ("Color.rgb(61, 80, 94)", "Color.rgb(214, 226, 235)"),
    ("setTextColor(Color.WHITE)", "setTextColor(Color.rgb(13, 35, 56))"),
    ("Color.rgb(208, 222, 231)", "Color.rgb(71, 92, 111)"),
]))
s = section(s, "private fun styleActionButton(", "private fun confirmCloudBackupOptIn(", lambda x: palette(x, [
    ("Color.rgb(177, 235, 111)", "Color.rgb(0, 94, 164)"),
    ("Color.rgb(37, 54, 69)", "Color.rgb(232, 242, 249)"),
    ("if (floating || primary) Color.rgb(12, 27, 30) else Color.rgb(232, 241, 246)", "if (primary) Color.WHITE else Color.rgb(13, 35, 56)"),
    ("Color.rgb(69, 90, 105)", "Color.rgb(205, 222, 234)"),
]))
s = once(s, "trackingStatusText.setTextColor(if (running) Color.rgb(177, 235, 111) else Color.rgb(193, 212, 222))",
         "trackingStatusText.setTextColor(if (running) Color.rgb(0, 111, 116) else Color.rgb(71, 92, 111))")
# Use dark system-bar icons on the light dashboard when supported by existing code.
s = section(s, "val navy = Color.rgb(246, 250, 253)", "val headerCard = LinearLayout(this)", lambda x: palette(x, [
    ("isAppearanceLightStatusBars = false", "isAppearanceLightStatusBars = true"),
    ("isAppearanceLightNavigationBars = false", "isAppearanceLightNavigationBars = true"),
]))
main.write_text(s, encoding="utf-8")

brand = pkg / "BrandDialog.kt"
b = brand.read_text(encoding="utf-8")
# Keep established API names and dialog actions. Colors are presentation only.
for old, new in [
    ("val navy = Color.rgb(13, 25, 38)", "val navy = Color.rgb(246, 250, 253)"),
    ("val panel = Color.rgb(16, 31, 44)", "val panel = Color.WHITE"),
    ("val card = Color.rgb(27, 45, 58)", "val card = Color.rgb(244, 249, 252)"),
    ("val border = Color.rgb(61, 80, 94)", "val border = Color.rgb(214, 226, 235)"),
    ("val lime = Color.rgb(177, 235, 111)", "val lime = Color.rgb(0, 94, 164)"),
    ("val white = Color.rgb(242, 248, 251)", "val white = Color.rgb(13, 35, 56)"),
    ("val muted = Color.rgb(188, 208, 219)", "val muted = Color.rgb(71, 92, 111)"),
    ("val danger = Color.rgb(255, 175, 171)", "val danger = Color.rgb(164, 36, 42)"),
    ("primary -> navy", "primary -> Color.WHITE"),
]:
    b = once(b, old, new)
b = palette(b, [
    ("Color.rgb(40, 64, 47)", "Color.rgb(222, 242, 239)"),
    ("Color.rgb(57, 39, 45)", "Color.rgb(255, 238, 238)"),
    ("Color.rgb(37, 54, 69)", "Color.rgb(232, 242, 249)"),
    ("Color.rgb(121, 70, 73)", "Color.rgb(218, 164, 164)"),
    ("Color.argb(40, 255, 255, 255)", "Color.argb(24, 0, 70, 125)"),
])
brand.write_text(b, encoding="utf-8")

for folder, tagline in [
    ("values", "The paths I travel become my own map."),
    ("values-ko", "내가 걸어온 길이, 나만의 지도가 된다"),
    ("values-ja", "歩いた道が、私だけの地図になる"),
]:
    p = base / "res" / folder / "strings.xml"
    x = p.read_text(encoding="utf-8")
    p.write_text(once(x, "</resources>", '    <string name="launch_intro_tagline">' + tagline + '</string>\n</resources>'), encoding="utf-8")

intro = pkg / "LaunchIntro.kt"
assert not intro.exists()
intro.write_text("""package com.earthunlock.app

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

/** Visual-only launch layer. No network, permissions, recording or storage access. */
internal object LaunchIntro {
    private const val HOLD_MS = 1050L
    private const val FADE_MS = 200L
    private fun dp(context: Context, n: Int) =
        (context.resources.displayMetrics.density * n + .5f).toInt()

    fun present(activity: Activity, host: FrameLayout, after: () -> Unit) {
        if (activity.isFinishing || activity.isDestroyed) return
        val accessibility = activity.getSystemService(Context.ACCESSIBILITY_SERVICE) as? AccessibilityManager
        if (accessibility?.isTouchExplorationEnabled == true) {
            after()
            return
        }
        val screen = FrameLayout(activity).apply {
            setBackgroundColor(0xff031124.toInt())
            isClickable = true
            isFocusable = true
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            elevation = dp(activity, 32).toFloat()
        }
        val art = ImageView(activity).apply {
            setImageResource(R.drawable.my_earth_launch_artwork)
            scaleType = ImageView.ScaleType.FIT_CENTER
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        screen.addView(art, FrameLayout.LayoutParams(-1, -1))
        val copy = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(activity, 24), 0, dp(activity, 24), 0)
        }
        fun text(value: CharSequence, size: Float, color: Int) = TextView(activity).apply {
            this.text = value
            textSize = size
            gravity = Gravity.CENTER
            setTextColor(color)
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        }
        copy.addView(text("MY EARTH", 30f, Color.WHITE))
        copy.addView(text(activity.getString(R.string.launch_intro_tagline), 19f, 0xffbcecff.toInt()),
            LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(activity, 12) })
        screen.addView(copy, FrameLayout.LayoutParams(-1, -2, Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        host.addView(screen, FrameLayout.LayoutParams(-1, -1))
        var completed = false
        fun finish() {
            if (completed) return
            completed = true
            host.removeView(screen)
            if (!activity.isFinishing && !activity.isDestroyed) after()
        }
        // Set the final art crop and text position BEFORE the first rendered frame.
        // Keep the visible hold independent of the Android starting-window animation.
        screen.viewTreeObserver.addOnPreDrawListener(object : android.view.ViewTreeObserver.OnPreDrawListener {
            override fun onPreDraw(): Boolean {
                if (screen.width <= 0 || screen.height <= 0) return true
                screen.viewTreeObserver.removeOnPreDrawListener(this)
                val wide = screen.width.toFloat() / screen.height > .74f
                art.scaleType = if (wide) ImageView.ScaleType.FIT_CENTER else ImageView.ScaleType.CENTER_CROP
                copy.translationY = screen.height * .21f
                screen.postOnAnimation {
                    screen.postDelayed({
                        if (!screen.isAttachedToWindow || activity.isFinishing || activity.isDestroyed) {
                            finish()
                        } else {
                            screen.animate().alpha(0f).setDuration(FADE_MS).withEndAction { finish() }.start()
                        }
                    }, HOLD_MS)
                }
                return true
            }
        })
    }
}

""", encoding="utf-8")

# Preserve the read-only timeline worker, local data and route-gap handling.
timeline = pkg / "TimelineActivity.kt"
t = timeline.read_text(encoding="utf-8")
for old, new in [
    ("private val ink = Color.rgb(29, 38, 35)", "private val ink = Color.rgb(13, 35, 56)"),
    ("private val muted = Color.rgb(89, 104, 99)", "private val muted = Color.rgb(71, 92, 111)"),
    ("private val green = Color.rgb(47, 103, 77)", "private val green = Color.rgb(0, 94, 164)"),
    ("private val tint = Color.rgb(220, 236, 224)", "private val tint = Color.rgb(214, 236, 251)"),
    ("    private var loadedMonth: YearMonth? = null", """    private var loadedMonth: YearMonth? = null
    private var todayMode = false
    private var listMode = false
    private lateinit var historyNavigation: LinearLayout
    private lateinit var viewSelector: LinearLayout
    private lateinit var titleLabel: TextView
    private lateinit var pointsText: TextView"""),
    ('        month = YearMonth.from(selected)\n        if (savedInstanceState?', '''        todayMode = savedInstanceState?.getBoolean("todayMode") ?: false
        listMode = savedInstanceState?.getBoolean("listMode") ?: false
        if (todayMode) selected = today
        month = YearMonth.from(selected)
        if (savedInstanceState?'''),
    ('''        header.addView(label(getString(R.string.timeline_title), 23f, ink, true).apply { gravity = Gravity.CENTER },
            LinearLayout.LayoutParams(0, -2, 1f))''', '''        titleLabel = label(getString(R.string.timeline_title), 21f, ink, true).apply { gravity = Gravity.CENTER }
        header.addView(titleLabel, LinearLayout.LayoutParams(0, -2, 1f))'''),
    ('        body.addView(navigation)\n', '''        historyNavigation = navigation
        viewSelector = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            background = shape(Color.rgb(231, 241, 249), 18)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }
        body.addView(viewSelector, widthHeight(-1, -2))
        spacer(body, 4, 8)
        body.addView(navigation)
'''),
    ('        body.addView(metrics, widthHeight(-1, -2))', '''        metrics.background = shape(Color.rgb(235, 244, 251), 16)
        metrics.setPadding(dp(8), dp(12), dp(8), dp(12))
        body.addView(metrics, widthHeight(-1, -2))
        pointsText = label("", 14f, muted).apply {
            background = shape(Color.rgb(235, 244, 251), 14)
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        spacer(body, 5, 10)
        body.addView(pointsText, widthHeight(-1, -2))'''),
    ('    private fun renderCalendar() {', '''    private fun renderCalendar() {
        renderViewSelector()
        titleLabel.text = getString(if (todayMode) R.string.design_today else R.string.timeline_title)
        historyNavigation.visibility = if (todayMode) View.GONE else View.VISIBLE
        monthlyTotal.visibility = if (todayMode) View.GONE else View.VISIBLE
        calendar.visibility = if (todayMode) View.GONE else View.VISIBLE'''),
    ('        calendar.removeAllViews()\n', '''        calendar.removeAllViews()
        dateText.text = dateFormat(R.string.timeline_date_format, selected)
        if (todayMode) return
        if (listMode) {
            renderHistoryList()
            return
        }
'''),
    ('        distanceText.text = "—"; areaText.text = "—"', '''        distanceText.text = "—"; areaText.text = "—"
        pointsText.text = getString(R.string.design_points, "—")'''),
    ('        val summary = detail.summary\n', '''        val summary = detail.summary
        pointsText.text = getString(R.string.design_points,
            summary?.let { String.format(locale, "%,d", it.fixCount) } ?: "—")
'''),
    ('        outState.putString("date", selected.toString())', '''        outState.putBoolean("todayMode", todayMode)
        outState.putBoolean("listMode", listMode)
        outState.putString("date", selected.toString())'''),
    ('            selected = selected.coerceAtMost(today); month = YearMonth.from(selected)', '''            selected = if (todayMode) today else selected.coerceAtMost(today); month = YearMonth.from(selected)'''),
]:
    t = once(t, old, new)
t = once(t, "    private fun load() {", """    private fun renderViewSelector() {
        viewSelector.removeAllViews()
        fun tab(textId: Int, active: Boolean, click: () -> Unit) {
            val b = BrandUi.button(this, getString(textId), primary = active).apply {
                textSize = 13f
                isSelected = active
                setOnClickListener { click() }
            }
            viewSelector.addView(b, LinearLayout.LayoutParams(0, -2, 1f).apply {
                marginStart = dp(2); marginEnd = dp(2)
            })
        }
        tab(R.string.design_today, todayMode) {
            if (!todayMode) {
                todayMode = true
                selected = today; month = YearMonth.from(today)
                days = emptyMap(); loadedMonth = null
                renderCalendar(); load()
            }
        }
        tab(R.string.design_calendar, !todayMode && !listMode) {
            val wasToday = todayMode
            todayMode = false; listMode = false
            renderCalendar()
            if (wasToday) load()
        }
        tab(R.string.design_list, !todayMode && listMode) {
            val wasToday = todayMode
            todayMode = false; listMode = true
            renderCalendar()
            if (wasToday) load()
        }
    }

    private fun renderHistoryList() {
        if (loadedMonth != month) {
            calendar.addView(label(getString(R.string.timeline_loading), 14f, muted))
            return
        }
        val entries = days.entries.sortedByDescending { it.key }
        if (entries.isEmpty()) {
            calendar.addView(label(getString(R.string.timeline_no_record), 14f, muted))
            return
        }
        for ((date, summary) in entries) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                background = shape(if (date == selected) tint else Color.rgb(239, 246, 251), 14)
                setPadding(dp(13), dp(10), dp(13), dp(10))
                minimumHeight = dp(56)
                isFocusable = true
                isSelected = date == selected
                setOnClickListener { selected = date; renderCalendar(); load() }
            }
            card.addView(label(dateFormat(R.string.timeline_date_format, date), 15f, ink, true))
            val areaLabel = summary.newAreaM2?.let { area(it) } ?: "—"
            card.addView(label(meters(summary.distanceMeters) + "  ·  " + areaLabel, 13f, muted))
            calendar.addView(card, widthHeight(-1, -2).apply { bottomMargin = dp(7) })
        }
    }

    private fun load() {""")
timeline.write_text(t, encoding="utf-8")
route = pkg / "TimelineRouteOverlay.kt"
r = route.read_text(encoding="utf-8")
r = once(r, "Color.rgb(59, 116, 82)", "Color.rgb(0, 112, 205)")
route.write_text(r, encoding="utf-8")

for folder, labels in [
    ("values", ("Today", "Calendar", "List", "Recorded points: %1$s")),
    ("values-ko", ("오늘의 발자취", "달력", "목록", "기록 포인트: %1$s개")),
    ("values-ja", ("今日の足跡", "カレンダー", "一覧", "記録地点：%1$s件")),
]:
    f = base / "res" / folder / "strings.xml"
    x = f.read_text(encoding="utf-8")
    rows = "".join('    <string name="' + name + '">' + value + '</string>\n'
                   for name, value in zip(("design_today","design_calendar","design_list","design_points"), labels))
    f.write_text(once(x, "</resources>", rows + "</resources>"), encoding="utf-8")


# Match the actual approved 5-1 screen arrangement: Today opens from the map,
# the calendar has a recent-record section, and the route card has measured stats.
main = pkg / "MainActivity.kt"
m = main.read_text(encoding="utf-8")
m = section(m, "val timelineButton = Button(this)", "recordActionButton = Button(this)", lambda x: palette(x, [
    ("text = getString(R.string.timeline_title)", "text = getString(R.string.design_today)"),
    ("contentDescription = getString(R.string.timeline_title)", "contentDescription = getString(R.string.design_today)"),
    ("startActivity(Intent(this@MainActivity, TimelineActivity::class.java))", 'startActivity(Intent(this@MainActivity, TimelineActivity::class.java).putExtra("design_today", true))'),
]))
main.write_text(m, encoding="utf-8")

t = timeline.read_text(encoding="utf-8")
t = once(t, 'todayMode = savedInstanceState?.getBoolean("todayMode") ?: false',
         'todayMode = savedInstanceState?.getBoolean("todayMode") ?: intent.getBooleanExtra("design_today", false)')
t = once(t, '    private lateinit var pointsText: TextView', '''    private lateinit var pointsText: TextView
    private lateinit var durationText: TextView
    private lateinit var recentRecords: LinearLayout''')
t = once(t, '        body.addView(calendar, widthHeight(-1, -2))', '''        body.addView(calendar, widthHeight(-1, -2))
        recentRecords = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        body.addView(recentRecords, widthHeight(-1, -2))''')
t = once(t, '        body.addView(pointsText, widthHeight(-1, -2))', '''        body.addView(pointsText, widthHeight(-1, -2))
        val motionCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = shape(Color.rgb(235, 244, 251), 16)
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        durationText = label("", 15f, ink, true)
        motionCard.addView(durationText, widthHeight(-1, -2))
        spacer(body, 5, 10)
        body.addView(motionCard, widthHeight(-1, -2))''')
t = once(t, '        calendar.visibility = if (todayMode) View.GONE else View.VISIBLE', '''        calendar.visibility = if (todayMode) View.GONE else View.VISIBLE
        renderRecentRecords()''')
t = once(t, '    private fun renderHistoryList() {', '''    private fun renderRecentRecords() {
        recentRecords.removeAllViews()
        recentRecords.visibility = if (todayMode || listMode) View.GONE else View.VISIBLE
        if (recentRecords.visibility != View.VISIBLE || loadedMonth != month || days.isEmpty()) return
        val heading = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        heading.addView(label(getString(R.string.design_recent), 16f, ink, true),
            LinearLayout.LayoutParams(0, -2, 1f))
        val all = BrandUi.button(this, getString(R.string.design_all)).apply {
            setOnClickListener { listMode = true; renderCalendar() }
        }
        heading.addView(all, widthHeight(-2, -2))
        recentRecords.addView(heading, widthHeight(-1, -2))
        appendHistoryRows(recentRecords, days.entries.sortedByDescending { it.key }.take(3))
    }

    private fun renderHistoryList() {''')
t = once(t, '''        for ((date, summary) in entries) {''', '''        appendHistoryRows(calendar, entries)
    }

    private fun appendHistoryRows(parent: LinearLayout, entries: List<Map.Entry<LocalDate, TimelineDay>>) {
        for ((date, summary) in entries) {''')
t = once(t, '            calendar.addView(card, widthHeight(-1, -2).apply { bottomMargin = dp(7) })',
         '            parent.addView(card, widthHeight(-1, -2).apply { bottomMargin = dp(7) })')
t = once(t, '        pointsText.text = getString(R.string.design_points, "—")', '''        pointsText.text = getString(R.string.design_points, "—")
        durationText.text = getString(R.string.design_duration, "—")''')
t = once(t, '''        pointsText.text = getString(R.string.design_points,
            summary?.let { String.format(locale, "%,d", it.fixCount) } ?: "—")''', '''        pointsText.text = getString(R.string.design_points,
            summary?.let { String.format(locale, "%,d", it.fixCount) } ?: "—")
        // Same accepted segments used by the recorded route. Do not count time
        // across GPS gaps or estimate movement from stationary/single fixes.
        // Distance uses the existing end-fix local-date attribution.
        var elapsedMs = 0L
        for (segment in detail.segments) {
            for (i in 1 until segment.size) {
                val delta = segment[i].time - segment[i-1].time
                if (delta > 0) elapsedMs += delta
            }
        }
        if (summary != null && elapsedMs > 0L) {
            val minutes = elapsedMs / 60_000L
            val seconds = elapsedMs / 1_000L % 60L
            durationText.text = getString(R.string.design_duration,
                String.format(locale, "%d:%02d:%02d", minutes / 60L, minutes % 60L, seconds))
        } else {
            durationText.text = getString(R.string.design_duration, "—")
        }''')
timeline.write_text(t, encoding="utf-8")
for folder, labels in [
    ("values", ("Recent records", "View all", "Recorded route time: %1$s")),
    ("values-ko", ("최근 발자취", "전체 보기", "기록 구간 시간: %1$s")),
    ("values-ja", ("最近の足跡", "すべて見る", "記録区間時間：%1$s")),
]:
    f = base / "res" / folder / "strings.xml"
    x = f.read_text(encoding="utf-8")
    rows = "".join('    <string name="' + name + '">' + value + '</string>\n'
                   for name, value in zip(("design_recent","design_all","design_duration"), labels))
    f.write_text(once(x, "</resources>", rows + "</resources>"), encoding="utf-8")


# Visual refinements after the first real emulator capture. Preserve geometry,
# erased-cell alpha, projection, GPS/database logic and tile provider.
fog_file = pkg / "FogOverlay.kt"
fog = fog_file.read_text(encoding="utf-8")
fog = once(fog, "Color.argb(225, 10, 20, 36)", "Color.argb(225, 224, 237, 247)")
fog_file.write_text(fog, encoding="utf-8")

main = pkg / "MainActivity.kt"
m = main.read_text(encoding="utf-8")
m = once(m, '''        headerCard.addView(android.view.View(this).apply {
            background = dashboardSurface(lime, 3, lime)
        }, LinearLayout.LayoutParams(dp(4), dp(40)).apply { marginEnd = dp(10) })''',
'''        headerCard.addView(android.widget.ImageView(this).apply {
            setImageResource(R.mipmap.ic_launcher)
            scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }, LinearLayout.LayoutParams(dp(36), dp(36)).apply { marginEnd = dp(10) })''')
m = section(m, "val headerCard = LinearLayout(this)", "map = MapView(this)", lambda x: palette(x, [
    ('text = "⋮"', 'text = "☰"'),
    ('textSize = 22f', 'textSize = 20f'),
]))
main.write_text(m, encoding="utf-8")

# More legible map controls and menu rows, keeping native button actions intact.
b = brand.read_text(encoding="utf-8")
b = once(b, "            row -> panel", "            row -> card")
b = once(b, "val right = if (trailingCheck && selected) icon(context, R.drawable.ic_brand_check, tint) else null",
'''val right = if (trailingCheck && selected) icon(context, R.drawable.ic_brand_check, tint) else null''')
brand.write_text(b, encoding="utf-8")

# Android 12+ creates its own starting window before Activity.onCreate.
# Suppress the duplicate launcher emblem only for MainActivity. Restore its
# original runtime theme before super.onCreate; other activities and launcher
# icon resources stay unchanged. The OS may still show a brief solid window.
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
manifest = base / "AndroidManifest.xml"
manifest_text = manifest.read_text(encoding="utf-8")
android_ns = "{http://schemas.android.com/apk/res/android}"
application = ET.fromstring(manifest_text).find("application")
assert application is not None
entries = [a for a in application.findall("activity")
           if a.get(android_ns + "name", "").split(".")[-1] == "MainActivity"]
assert len(entries) == 1
entry = entries[0]
original_theme = entry.get(android_ns + "theme") or application.get(android_ns + "theme")
assert original_theme and re.fullmatch(r"@(?:android:)?style/[A-Za-z0-9_.]+", original_theme), original_theme
theme_name = "MyEarthIntroStartingTheme"
new_theme = "@style/" + theme_name
name = entry.get(android_ns + "name")
tag_re = re.compile(r'<activity\b(?=[^>]*\bandroid:name\s*=\s*["\']' + re.escape(name) + r'["\'])[^>]*>')
tags = list(tag_re.finditer(manifest_text))
assert len(tags) == 1
tag = tags[0].group()
if entry.get(android_ns + "theme"):
    updated_tag = re.sub(r'android:theme\s*=\s*["\'][^"\']*["\']', 'android:theme="' + new_theme + '"', tag, count=1)
else:
    updated_tag = tag[:-1] + '\n            android:theme="' + new_theme + '">'
new_manifest = manifest_text[:tags[0].start()] + updated_tag + manifest_text[tags[0].end():]
# Confirm that the sole semantic manifest change is the launch activity theme.
parsed = ET.fromstring(new_manifest)
parsed_entry = [a for a in parsed.find("application").findall("activity")
                if a.get(android_ns + "name") == name][0]
assert parsed_entry.get(android_ns + "theme") == new_theme
if entry.get(android_ns + "theme"):
    parsed_entry.set(android_ns + "theme", entry.get(android_ns + "theme"))
else:
    del parsed_entry.attrib[android_ns + "theme"]
assert ET.tostring(parsed) == ET.tostring(ET.fromstring(manifest_text))
manifest.write_text(new_manifest, encoding="utf-8")

for folder, modern in [("values", False), ("values-v31", True)]:
    dest = base / "res" / folder / "intro_starting_theme.xml"
    dest.parent.mkdir(parents=True, exist_ok=True)
    assert not dest.exists()
    extra = """        <item name="android:windowSplashScreenBackground">#031124</item>
        <item name="android:windowSplashScreenAnimatedIcon">@drawable/intro_transparent_icon</item>
        <item name="android:windowSplashScreenIconBackgroundColor">#00000000</item>
""" if modern else ""
    dest.write_text('<resources>\n    <style name="' + theme_name + '" parent="' + escape(original_theme) + '">\n'
                    '        <item name="android:windowBackground">@android:color/transparent</item>\n'
                    '        <item name="android:windowDisablePreview">true</item>\n'
                    '        <item name="android:windowShowWallpaper">true</item>\n'
                    + extra + '    </style>\n</resources>\n', encoding="utf-8")
transparent = base / "res/drawable/intro_transparent_icon.xml"
assert not transparent.exists()
transparent.write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#00000000" android:pathData="M0,0 L108,0 L108,108 L0,108 Z" />
</vector>
""", encoding="utf-8")
runtime_theme = ("android.R.style." if original_theme.startswith("@android:") else "R.style.") + original_theme.split("/")[-1].replace(".", "_")
m = main.read_text(encoding="utf-8")
m = once(m, "        super.onCreate(savedInstanceState)",
         "        setTheme(" + runtime_theme + ")\n"
         "        super.onCreate(savedInstanceState)\n"
         "        if (android.os.Build.VERSION.SDK_INT >= 31) {\n"
         "            splashScreen.setOnExitAnimationListener { it.remove() }\n"
         "        }")
main.write_text(m, encoding="utf-8")
print("Launch preview suppressed where supported; original opaque runtime theme restored:", original_theme)

assert protected() == before, "Unrelated source changed"
print("Draft 5-1 launch/dashboard/menu source applied. Version intentionally unchanged.")

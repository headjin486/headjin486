#!/usr/bin/env python3
"""Presentation-only refinements for the approved v0.10.54 timeline."""
from pathlib import Path
import hashlib
import sys
import xml.etree.ElementTree as ET

root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
src = base / "java/com/earthunlock/app"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"Unexpected v0.10.54 source; expected exactly one occurrence of {old[:100]!r}")
    return text.replace(old, new, 1)

# Explicitly guard every non-presentation source file, manifest, and other
# resource. The timeline reader, SQLite schema, permission/signing/backup code
# and existing null vs exact-zero calculations must remain byte-for-byte.
allowed = {
    base / "java/com/earthunlock/app/TimelineActivity.kt",
    base / "java/com/earthunlock/app/TimelineRouteOverlay.kt",
    base / "res/values/strings.xml",
    base / "res/values-ko/strings.xml",
}
def protected():
    return {p.relative_to(base): hashlib.sha256(p.read_bytes()).digest()
            for p in base.rglob("*") if p.is_file() and p not in allowed}
before = protected()

activity = src / "TimelineActivity.kt"
s = activity.read_text()
s = replace_once(s, "import android.app.Activity\n", "import android.app.Activity\nimport android.app.AlertDialog\nimport android.content.res.ColorStateList\n")
s = replace_once(s, "import android.graphics.drawable.GradientDrawable\n", "import android.graphics.Rect\nimport android.graphics.drawable.GradientDrawable\nimport android.graphics.drawable.RippleDrawable\nimport android.text.Layout\n")
s = replace_once(s, "import org.osmdroid.views.MapView\n", "import org.osmdroid.views.MapView\nimport org.osmdroid.views.CustomZoomButtonsController\nimport kotlin.math.ceil\n")
s = replace_once(s, "    private lateinit var attribution: TextView\n", "    private lateinit var attribution: TextView\n    private lateinit var fallbackAttribution: TextView\n    private lateinit var zoomControls: LinearLayout\n")
s = replace_once(s, """        spacer(body, 16)
        calendar = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        body.addView(calendar, widthHeight(-1, -2))
        spacer(body, 16)
        body.addView(View(this).apply { setBackgroundColor(Color.rgb(226, 231, 228)) }, widthHeight(-1, dp(1)))
        spacer(body, 16)
        dateText = label("", 20f, ink, true)
        body.addView(dateText, widthHeight(-1, -2))
        spacer(body, 10)""", """        spacer(body, 12)
        calendar = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        body.addView(calendar, widthHeight(-1, -2))
        spacer(body, 12)
        body.addView(View(this).apply { setBackgroundColor(Color.rgb(226, 231, 228)) }, widthHeight(-1, dp(1)))
        spacer(body, 12)
        dateText = label("", 20f, ink, true)
        // The clickable licence credit remains visible immediately adjacent to
        // the map whenever tiles are visible. No overlay obscures the route.
        attribution = label("© OpenStreetMap contributors · ODbL", 10.5f, muted).apply {
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            contentDescription = getString(R.string.timeline_attribution_link)
            minHeight = dp(40)
            setOnClickListener {
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright"))) }
            }
            visibility = View.INVISIBLE
        }
        body.addView(TimelineDateHeader(this, dateText, attribution, dp(8)), widthHeight(-1, -2))
        spacer(body, 6)""")
s = replace_once(s, """            setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true)
            controller.setZoom(15.0)""", """            setTileSource(TileSourceFactory.MAPNIK); setMultiTouchControls(true)
            zoomController.setVisibility(CustomZoomButtonsController.Visibility.NEVER)
            controller.setZoom(15.0)""")
s = replace_once(s, """        attribution = label("© OpenStreetMap contributors · ODbL", 10f, ink).apply {
            setPadding(dp(6), dp(4), dp(6), dp(4)); background = shape(Color.argb(230,255,255,255), 6)
            setOnClickListener {
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright"))) }
            }
            visibility = View.GONE
        }
        mapFrame.addView(attribution, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.START).apply {
            bottomMargin = dp(5); marginStart = dp(5)
        })""", """        // Replace the library's large bottom-centre controls. 48dp touch
        // targets, individually labelled, still support one-handed zoom.
        zoomControls = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
        }
        fun zoomControl(symbol: String, desc: Int, click: () -> Unit) =
            control(symbol, desc, click).apply {
                textSize = 23f
                setTextColor(green)
                background = RippleDrawable(
                    ColorStateList.valueOf(Color.argb(40, 47, 103, 77)),
                    shape(Color.argb(246, 255, 255, 255), 12), null)
                elevation = dp(2).toFloat()
            }
        zoomControls.addView(zoomControl("+", R.string.timeline_zoom_in) { map.controller.zoomIn() },
            widthHeight(dp(48), dp(48)))
        zoomControls.addView(zoomControl("−", R.string.timeline_zoom_out) { map.controller.zoomOut() },
            widthHeight(dp(48), dp(48)).apply { topMargin = dp(5) })
        mapFrame.addView(zoomControls, FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM or Gravity.END).apply {
            bottomMargin = dp(10); marginEnd = dp(10)
        })
        // If the map remains visible while its header scrolls out of the
        // viewport, retain visible attribution on the exposed map itself.
        fallbackAttribution = label("© OpenStreetMap contributors · ODbL", 10.5f, ink).apply {
            setPadding(dp(6), dp(4), dp(6), dp(4))
            background = shape(Color.argb(246, 255, 255, 255), 8)
            contentDescription = getString(R.string.timeline_attribution_link)
            setOnClickListener {
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/copyright"))) }
            }
            visibility = View.INVISIBLE
        }
        mapFrame.addView(fallbackAttribution, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START)
            .apply { topMargin = dp(6); marginStart = dp(8) })
        scroll.setOnScrollChangeListener { _, _, _, _, _ -> updateAttributionFallback() }
        mapFrame.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> updateAttributionFallback() }""")
s = replace_once(s, """        body.addView(mapFrame, widthHeight(-1, dp(212)))
        spacer(body, 14)""", """        body.addView(mapFrame, widthHeight(-1, dp(234)))
        spacer(body, 12)""")
s = replace_once(s, """        spacer(body, 12)
        body.addView(label(getString(R.string.timeline_history_note), 12f, muted))""", """        spacer(body, 6)
        val help = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        help.addView(label(getString(R.string.timeline_history_summary), 12f, muted),
            LinearLayout.LayoutParams(0, -2, 1f))
        val info = control("ⓘ", R.string.timeline_history_info) {
            AlertDialog.Builder(this)
                .setTitle(R.string.timeline_history_info)
                .setMessage(getString(R.string.timeline_history_note) + "\\n\\n" + getString(R.string.timeline_dash_note))
                .setPositiveButton(android.R.string.ok, null)
                .show()
        }.apply { textSize = 21f; setTextColor(muted) }
        help.addView(info, widthHeight(dp(48), dp(48)))
        body.addView(help, widthHeight(-1, -2))""")
s = replace_once(s, "LinearLayout.LayoutParams(0, dp(28), 1f)", "LinearLayout.LayoutParams(0, dp(25), 1f)")
s = replace_once(s, "weekRow.addView(View(this), LinearLayout.LayoutParams(0, dp(55), 1f))", "weekRow.addView(View(this), LinearLayout.LayoutParams(0, dp(48), 1f))")
s = replace_once(s, "weekRow.addView(cell, LinearLayout.LayoutParams(0, dp(55), 1f)", "weekRow.addView(cell, LinearLayout.LayoutParams(0, dp(48), 1f)")
# Retain the 48dp reference height, but allow larger system text sizes to
# increase the cell so that the day and recorded distance remain legible.
s = replace_once(s, """        val count = ((offset + month.lengthOfMonth() + 6) / 7) * 7
        for (week""", """        val count = ((offset + month.lengthOfMonth() + 6) / 7) * 7
        val cellHeight = dp(48).coerceAtLeast((dp(48) * resources.configuration.fontScale).toInt())
        val valueHeight = dp(19).coerceAtLeast((dp(19) * resources.configuration.fontScale).toInt())
        for (week""")
s = replace_once(s, "weekRow.addView(View(this), LinearLayout.LayoutParams(0, dp(48), 1f))", "weekRow.addView(View(this), LinearLayout.LayoutParams(0, cellHeight, 1f))")
s = replace_once(s, "weekRow.addView(cell, LinearLayout.LayoutParams(0, dp(48), 1f)", "weekRow.addView(cell, LinearLayout.LayoutParams(0, cellHeight, 1f)")
s = replace_once(s, "cell.addView(value, widthHeight(-1, dp(19)))", "cell.addView(value, widthHeight(-1, valueHeight))")
s = replace_once(s, "map.setUseDataConnection(false); map.visibility = View.INVISIBLE; attribution.visibility = View.GONE", "map.setUseDataConnection(false); map.visibility = View.INVISIBLE; attribution.visibility = View.INVISIBLE\n        zoomControls.visibility = View.GONE\n        fallbackAttribution.visibility = View.INVISIBLE")
s = replace_once(s, "attribution.visibility = View.VISIBLE; stateText.visibility = View.GONE", "attribution.visibility = View.VISIBLE; zoomControls.visibility = View.VISIBLE; stateText.visibility = View.GONE\n        mapFrame.post { updateAttributionFallback() }")
s = replace_once(s, "    override fun onResume() {", """    private fun updateAttributionFallback() {
        if (!::fallbackAttribution.isInitialized || map.visibility != View.VISIBLE) {
            if (::fallbackAttribution.isInitialized) fallbackAttribution.visibility = View.INVISIBLE
            return
        }
        val headerVisible = Rect()
        val mapVisible = Rect()
        val headerFullyVisible = attribution.getLocalVisibleRect(headerVisible) &&
            headerVisible.width() >= attribution.width && headerVisible.height() >= attribution.height
        if (headerFullyVisible || !mapFrame.getLocalVisibleRect(mapVisible) ||
            mapVisible.height() < fallbackAttribution.height + dp(8)) {
            fallbackAttribution.visibility = View.INVISIBLE
            return
        }
        val params = fallbackAttribution.layoutParams as FrameLayout.LayoutParams
        val top = mapVisible.top + dp(4)
        if (params.topMargin != top) {
            params.topMargin = top
            fallbackAttribution.layoutParams = params
        }
        fallbackAttribution.visibility = View.VISIBLE
    }

    override fun onResume() {""")
# Adapt to actual measured width, language and large system font sizes.
s += """
/** Keep date and visible licence adjacent; stack rather than truncate if needed. */
private class TimelineDateHeader(
    context: Context,
    private val date: TextView,
    private val credit: TextView,
    private val gap: Int
) : LinearLayout(context) {
    init {
        orientation = HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        addView(date, LayoutParams(0, -2, 1f))
        addView(credit, LayoutParams(-2, -2).apply { marginStart = gap })
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        fun naturalWidth(view: TextView) =
            ceil(Layout.getDesiredWidth(view.text, view.paint).toDouble()).toInt() +
                view.compoundPaddingLeft + view.compoundPaddingRight
        val available = View.MeasureSpec.getSize(widthMeasureSpec) - paddingLeft - paddingRight
        val stack = View.MeasureSpec.getMode(widthMeasureSpec) != View.MeasureSpec.UNSPECIFIED &&
            naturalWidth(date) + naturalWidth(credit) + gap > available
        if (stack != (orientation == VERTICAL)) {
            orientation = if (stack) VERTICAL else HORIZONTAL
            date.layoutParams = if (stack) LayoutParams(-1, -2) else LayoutParams(0, -2, 1f)
            credit.layoutParams = if (stack) LayoutParams(-1, -2) else
                LayoutParams(-2, -2).apply { marginStart = gap }
        }
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }
}
"""
activity.write_text(s, encoding="utf-8")

route = src / "TimelineRouteOverlay.kt"
r = route.read_text()
r = replace_once(r, """    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(59, 116, 82); style = Paint.Style.STROKE; strokeWidth = 2.5f * density""", """    // Subtle pale casing separates the green route from busy tile details;
    // both strokes use the identical original GPS segment path.
    private val casing = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.argb(120, 249, 252, 248); style = Paint.Style.STROKE; strokeWidth = 4.25f * density
        strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND
    }
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.rgb(59, 116, 82); style = Paint.Style.STROKE; strokeWidth = 2.25f * density""")
r = replace_once(r, "        canvas.drawPath(path, line)", "        canvas.drawPath(path, casing)\n        canvas.drawPath(path, line)")
route.write_text(r, encoding="utf-8")

strings = {
    "values": {
        "timeline_attribution_link": "OpenStreetMap contributors · ODbL — open map licence",
        "timeline_zoom_in": "Zoom in",
        "timeline_zoom_out": "Zoom out",
        "timeline_history_summary": "Device time zone · — = unavailable",
        "timeline_history_info": "About timeline records",
        "timeline_dash_note": "A dash (—) means the daily value cannot be determined from local records. A displayed zero means the measured value is zero. Earlier records may include distance but not exact daily reveal area.",
    },
    "values-ko": {
        "timeline_attribution_link": "OpenStreetMap contributors · ODbL — 지도 라이선스 열기",
        "timeline_zoom_in": "지도 확대",
        "timeline_zoom_out": "지도 축소",
        "timeline_history_summary": "기기 시간대 기준 · —는 확인 불가",
        "timeline_history_info": "기록 기준 안내",
        "timeline_dash_note": "—는 기기에 남은 기록으로 해당 수치를 확인할 수 없다는 뜻입니다. 0은 확인된 값이 0이라는 뜻입니다. 과거 기록은 이동 거리는 남아 있어도 일별 신규 공개 면적을 확인할 수 없을 수 있습니다.",
    },
}
for folder, values in strings.items():
    path = base / "res" / folder / "strings.xml"
    text = path.read_text()
    insertion = "".join(f'    <string name="{k}">{v}</string>\n' for k, v in values.items())
    text = replace_once(text, "</resources>", insertion + "</resources>")
    path.write_text(text, encoding="utf-8")
    names = [e.get("name") for e in ET.parse(path).getroot()]
    assert len(names) == len(set(names)), f"Duplicate strings: {folder}"

for p in (root / "app/build.gradle.kts", root / "scripts/verify-play-release-policy.py"):
    text = replace_once(p.read_text(), "versionCode = 107", "versionCode = 108")
    text = replace_once(text, 'versionName = "0.10.54"', 'versionName = "0.10.55"')
    p.write_text(text, encoding="utf-8")

assert "val desc = if (daily != null) meters(daily.distanceMeters) else \"—\"" in s
assert 'areaText.text = summary?.newAreaM2?.let { area(it) } ?: "—"' in s
assert "mapFrame.addView(attribution" not in s
assert "zoomController.setVisibility(CustomZoomButtonsController.Visibility.NEVER)" in s
assert "TimelineDateHeader(this, dateText, attribution" in s
assert "setMultiTouchControls(true)" in s
assert before == protected(), "Unexpected non-UI application source change"
print("v0.10.55 presentation changes applied — non-UI code and manifest byte-identical, null/zero unchanged.")

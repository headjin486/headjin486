#!/usr/bin/env python3
"""Draft 0.10.68 visual-only increment: automatic intro and light dashboard/menu.
Apply after apply_v1067_icon.py. Deliberately does not bump release version.
"""
from pathlib import Path
import hashlib
import sys

root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
pkg = base / "java/com/earthunlock/app"
allowed = {
    "java/com/earthunlock/app/MainActivity.kt",
    "java/com/earthunlock/app/BrandDialog.kt",
    "java/com/earthunlock/app/LaunchIntro.kt",
    *("res/" + d + "/strings.xml" for d in ("values", "values-ko", "values-ja")),
}
def protected():
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()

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
import android.graphics.*
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityManager
import android.widget.FrameLayout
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
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(0xff031124.toInt(), 0xff061d3c.toInt(), 0xff092d53.toInt()))
            isClickable = true
            isFocusable = true
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            elevation = dp(activity, 32).toFloat()
        }
        screen.addView(EarthArtwork(activity), FrameLayout.LayoutParams(-1, -1))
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
        // Start timing after layout, not before the first visible frame.
        screen.post {
            if (!screen.isAttachedToWindow) return@post
            copy.translationY = screen.height * .19f
            screen.postDelayed({
                if (!screen.isAttachedToWindow || activity.isFinishing || activity.isDestroyed) {
                    finish()
                } else {
                    screen.animate().alpha(0f).setDuration(FADE_MS).withEndAction { finish() }.start()
                }
            }, HOLD_MS)
        }
    }
}

/** Static decorative globe and route; not a map or actual user location. */
private class EarthArtwork(context: Context) : View(context) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG)
    private val route = Path()
    override fun onDraw(c: Canvas) {
        super.onDraw(c)
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0 || h <= 0) return
        val cx = w * .5f
        val cy = h * .92f
        val r = minOf(w * .88f, h * .53f)
        p.shader = null
        p.style = Paint.Style.FILL
        p.color = 0x90d3efff.toInt()
        for (i in 0 until 36) {
            val x = ((i * 149 + 37) % 997) / 997f * w
            val y = ((i * 211 + 53) % 991) / 991f * h * .62f
            c.drawCircle(x, y, if (i % 7 == 0) 1.8f else .9f, p)
        }
        p.shader = RadialGradient(cx, cy, r * 1.16f,
            intArrayOf(0x001177bb, 0x0066bbff, 0x7556c9ff, 0x001177bb),
            floatArrayOf(0f, .78f, .88f, 1f), Shader.TileMode.CLAMP)
        c.drawCircle(cx, cy, r * 1.16f, p)
        p.shader = RadialGradient(cx - r * .3f, cy - r * .6f, r * 1.5f,
            intArrayOf(0xff2679aa.toInt(), 0xff104b75.toInt(), 0xff041526.toInt()),
            null, Shader.TileMode.CLAMP)
        c.drawCircle(cx, cy, r, p)
        p.shader = null
        c.save()
        val disc = Path().apply { addCircle(cx, cy, r, Path.Direction.CW) }
        c.clipPath(disc)
        p.color = 0x3554bbd7
        p.style = Paint.Style.STROKE
        p.strokeWidth = 1.2f
        for (i in -2..2) {
            c.drawOval(cx-r, cy-r*.26f+i*r*.29f, cx+r, cy+r*.26f+i*r*.29f, p)
            val k = .18f + (i+2)*.17f
            c.drawOval(cx-r*k, cy-r, cx+r*k, cy+r, p)
        }
        route.reset()
        route.moveTo(cx-r*.76f, cy+r*.02f)
        route.cubicTo(cx-r*.48f, cy-r*.05f, cx-r*.64f, cy-r*.28f, cx-r*.31f, cy-r*.29f)
        route.cubicTo(cx-r*.05f, cy-r*.30f, cx-r*.30f, cy-r*.58f, cx+r*.04f, cy-r*.53f)
        route.cubicTo(cx+r*.28f, cy-r*.49f, cx+r*.31f, cy-r*.70f, cx+r*.50f, cy-r*.70f)
        p.strokeCap = Paint.Cap.ROUND
        p.strokeJoin = Paint.Join.ROUND
        p.color = 0x5556caff
        p.strokeWidth = r*.035f
        c.drawPath(route,p)
        p.color = 0xff8df3ff.toInt()
        p.strokeWidth = r*.011f
        c.drawPath(route,p)
        p.style = Paint.Style.FILL
        c.drawCircle(cx+r*.50f, cy-r*.70f, r*.025f, p)
        c.restore()
        p.style = Paint.Style.STROKE
        p.color = 0xff52bfff.toInt()
        p.strokeWidth = r*.009f
        c.drawCircle(cx,cy,r,p)
        p.style = Paint.Style.FILL
    }
}
""", encoding="utf-8")
assert protected() == before, "Unrelated source changed"
print("Draft 5-1 launch/dashboard/menu source applied. Version intentionally unchanged.")

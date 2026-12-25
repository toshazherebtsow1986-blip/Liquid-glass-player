from pathlib import Path
import sys
root = Path(sys.argv[1])
p = root / 'app/src/main/java/ru/anton/glassplayer/GlassPlayerView.kt'
s = p.read_text(encoding='utf-8')
# Clean and correct imports, then add math functions used by the lens profile.
s=s.replace('import android.animation.AnimatorListenerAdapter\nimport android.animation.AnimatorListenerAdapter\n','import android.animation.AnimatorListenerAdapter\n')
s=s.replace('import android.view.animation.TimeInterpolator','import android.animation.TimeInterpolator')
for imp in ['import kotlin.math.asin\n','import kotlin.math.atan\n','import kotlin.math.pow\n','import kotlin.math.sin\n','import kotlin.math.tan\n']:
    if imp.strip() not in s:
        s=s.replace('import kotlin.math.exp\n', 'import kotlin.math.exp\n'+imp)
# Correct spring type arithmetic.
s=s.replace('cos(11.5f * input)', 'cos((11.5f * input).toDouble()).toFloat()')
# Add shimmer animator field.
s=s.replace('    private var bodyAnimator: ValueAnimator? = null\n', '    private var bodyAnimator: ValueAnimator? = null\n    private var shimmerAnimator: ValueAnimator? = null\n')
# Make glass respond to media artwork color.
s=s.replace('''        if (model.artwork != null) {
            pillCover.setImageBitmap(model.artwork)
            largeCover.setImageBitmap(model.artwork)
        } else {''','''        glassDrawable.setPlaying(model.isPlaying)
        if (model.artwork != null) {
            pillCover.setImageBitmap(model.artwork)
            largeCover.setImageBitmap(model.artwork)
            glassDrawable.setAccentColor(sampleAccent(model.artwork))
        } else {
            glassDrawable.setAccentColor(Color.rgb(151, 221, 226))''')
# Add helpers / animator methods before roundedOutline.
needle='''    private fun roundedOutline(radius: Int) = object : ViewOutlineProvider() {'''
insert='''    private fun sampleAccent(bitmap: Bitmap): Int {
        return try {
            val sample = Bitmap.createScaledBitmap(bitmap, 1, 1, true)
            val color = sample.getPixel(0, 0)
            if (sample !== bitmap) sample.recycle()
            color
        } catch (_: Exception) {
            Color.rgb(151, 221, 226)
        }
    }

    private fun updateGlassMotion(playing: Boolean) {
        if (playing && isAttachedToWindow) {
            if (shimmerAnimator?.isRunning == true) return
            shimmerAnimator?.cancel()
            shimmerAnimator = ValueAnimator.ofFloat(0f, 1f).apply {
                duration = 8200L
                repeatCount = ValueAnimator.INFINITE
                repeatMode = ValueAnimator.RESTART
                addUpdateListener { animator ->
                    glassDrawable.phase = animator.animatedValue as Float
                }
                start()
            }
        } else {
            shimmerAnimator?.cancel()
            shimmerAnimator = null
            glassDrawable.phase = 0.38f
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        updateGlassMotion(statusMark.isPlaying)
    }

    override fun onDetachedFromWindow() {
        shimmerAnimator?.cancel()
        shimmerAnimator = null
        super.onDetachedFromWindow()
    }

'''+needle
if needle not in s: raise SystemExit('roundedOutline marker not found')
s=s.replace(needle,insert)
# Keep animation state in sync whenever player model changes.
s=s.replace('''        statusMark.isPlaying = model.isPlaying
        statusMark.invalidate()
''','''        statusMark.isPlaying = model.isPlaying
        statusMark.invalidate()
        updateGlassMotion(model.isPlaying)
''')
# Replace old drawable class through the final class brace.
start=s.index('    /**\n     * Borderless Liquid Glass:')
new=r'''    /**
     * Liquid lens surface inspired by the supplied SVG displacement-map material.
     * Android overlay windows cannot sample and displace arbitrary pixels behind them;
     * the system provides the backdrop blur while this drawable builds the optical rim,
     * Fresnel falloff, chromatic edge separation and moving caustic highlights.
     */
    private class LiquidGlassDrawable(private val density: Float) : Drawable() {
        var expanded: Boolean = false
            set(value) { field = value; invalidateSelf() }

        var phase: Float = 0.38f
            set(value) { field = value.coerceIn(0f, 1f); invalidateSelf() }

        private var accentColor: Int = Color.rgb(151, 221, 226)
        private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
        private val glow = Paint(Paint.ANTI_ALIAS_FLAG)
        private val rim = Paint(Paint.ANTI_ALIAS_FLAG)
        private val dispersion = Paint(Paint.ANTI_ALIAS_FLAG)
        private val reflection = Paint(Paint.ANTI_ALIAS_FLAG)
        private val boundsF = RectF()
        private val inner = RectF()
        private val path = Path()

        fun setAccentColor(color: Int) {
            accentColor = Color.rgb(Color.red(color), Color.green(color), Color.blue(color))
            invalidateSelf()
        }

        fun setPlaying(playing: Boolean) {
            if (!playing) phase = 0.38f
        }

        private fun dp(value: Float): Float = value * density

        private fun curve(t: Float): Float {
            val safe = t.coerceIn(0f, 1f)
            return (1f - (1f - safe).pow(4f)).coerceAtLeast(0f).pow(0.25f)
        }

        /** Same refraction profile used by the HTML lens map, reduced to a rim-light strength. */
        private fun lensBend(distance: Float, edge: Float): Float {
            val t = (distance / edge).coerceIn(0f, 0.999f)
            val next = (t + 0.01f).coerceAtMost(1f)
            val slope = (curve(next) - curve(t)) / (next - t).coerceAtLeast(0.001f)
            val angle = kotlin.math.atan(slope * 0.34f)
            val refracted = kotlin.math.asin((kotlin.math.sin(angle) / 1.5f).coerceIn(-0.98f, 0.98f))
            val offset = (curve(t) * dp(4.6f) + dp(2f)) * kotlin.math.tan(angle - refracted)
            return offset.coerceIn(0f, dp(3.2f))
        }

        override fun draw(canvas: Canvas) {
            if (bounds.isEmpty) return
            boundsF.set(bounds)
            val radius = dp(if (expanded) 34f else 26f)
            val save = canvas.save()
            path.reset()
            path.addRoundRect(boundsF, radius, radius, Path.Direction.CW)
            canvas.clipPath(path)

            // Deep translucent body: the actual behind-content blur is supplied by WindowManager.
            fill.shader = LinearGradient(
                boundsF.left, boundsF.top, boundsF.right, boundsF.bottom,
                intArrayOf(
                    Color.argb(105, 235, 250, 255),
                    Color.argb(70, 157, 202, 216),
                    Color.argb(66, 75, 111, 137),
                    Color.argb(104, 13, 26, 43)
                ), null, Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(boundsF, radius, radius, fill)

            // Artwork-tinted internal glow, like light caught inside a thick lens.
            val ar = Color.red(accentColor)
            val ag = Color.green(accentColor)
            val ab = Color.blue(accentColor)
            glow.shader = RadialGradient(
                boundsF.left + boundsF.width() * 0.19f,
                boundsF.top + boundsF.height() * 0.04f,
                boundsF.width() * 0.86f,
                intArrayOf(
                    Color.argb(58, 255, 255, 255),
                    Color.argb(34, ar, ag, ab),
                    Color.TRANSPARENT
                ), floatArrayOf(0f, 0.38f, 1f), Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(boundsF, radius, radius, glow)

            glow.shader = RadialGradient(
                boundsF.right - radius * 0.65f,
                boundsF.bottom - radius * 0.45f,
                boundsF.width() * 0.53f,
                intArrayOf(Color.argb(44, ar, ag, ab), Color.TRANSPARENT),
                null, Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(boundsF, radius, radius, glow)

            // Fresnel response: the rim gains intensity as the view approaches a grazing angle.
            val edgeDepth = dp(8.5f)
            val topStrength = lensBend(dp(1.4f), edgeDepth)
            val middleStrength = lensBend(edgeDepth * 0.48f, edgeDepth)
            val bottomStrength = lensBend(edgeDepth * 0.82f, edgeDepth)
            val rimAlpha = (24 + (topStrength + middleStrength + bottomStrength) * 2.5f).toInt().coerceIn(24, 52)

            inner.set(boundsF)
            inner.inset(dp(1.15f), dp(1.15f))
            rim.style = Paint.Style.STROKE
            rim.strokeWidth = dp(1.05f)
            rim.shader = LinearGradient(
                inner.left, inner.top, inner.right, inner.bottom,
                intArrayOf(
                    Color.argb(rimAlpha, 255, 255, 255),
                    Color.argb(18, ar, ag, ab),
                    Color.argb(9, 255, 255, 255),
                    Color.argb(31, ar, ag, ab)
                ), floatArrayOf(0f, 0.32f, 0.72f, 1f), Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(inner, radius - dp(1f), radius - dp(1f), rim)
            rim.shader = null
            rim.style = Paint.Style.FILL

            // Two very subtle offset contours suggest RGB channel separation at the lens edge.
            // They are optical highlights, not a hard full-strength outline.
            dispersion.style = Paint.Style.STROKE
            dispersion.strokeWidth = dp(1.05f)
            dispersion.color = Color.argb(23, 174, 238, 255)
            inner.set(boundsF)
            inner.inset(dp(2.0f), dp(1.65f))
            canvas.drawRoundRect(inner, radius - dp(2f), radius - dp(2f), dispersion)
            dispersion.color = Color.argb(17, 255, 183, 218)
            inner.set(boundsF)
            inner.inset(dp(1.1f), dp(2.75f))
            canvas.drawRoundRect(inner, radius - dp(2f), radius - dp(2f), dispersion)
            dispersion.style = Paint.Style.FILL

            // Corner caustics use the same rounded-rectangle edge-distance profile as the HTML map.
            val cornerRadius = dp(42f)
            val cornerSpecs = arrayOf(
                floatArrayOf(boundsF.left + radius * 0.72f, boundsF.top + radius * 0.72f),
                floatArrayOf(boundsF.right - radius * 0.72f, boundsF.top + radius * 0.72f),
                floatArrayOf(boundsF.left + radius * 0.72f, boundsF.bottom - radius * 0.72f),
                floatArrayOf(boundsF.right - radius * 0.72f, boundsF.bottom - radius * 0.72f)
            )
            cornerSpecs.forEachIndexed { index, point ->
                val bend = lensBend(dp(if (index < 2) 1.8f else 4.8f), edgeDepth)
                val alpha = (18f + bend * 8f).toInt().coerceIn(18, 38)
                glow.shader = RadialGradient(
                    point[0], point[1], cornerRadius,
                    intArrayOf(Color.argb(alpha, 250, 255, 255), Color.argb(0, ar, ag, ab)),
                    null, Shader.TileMode.CLAMP
                )
                canvas.drawCircle(point[0], point[1], cornerRadius, glow)
            }

            // Soft moving specular stripe; it only animates while music is playing.
            val shimmerCenter = boundsF.left + radius + (boundsF.width() - radius * 2f) * phase
            val shimmerWidth = dp(52f)
            canvas.save()
            canvas.rotate(-13f, shimmerCenter, boundsF.centerY())
            reflection.shader = LinearGradient(
                shimmerCenter - shimmerWidth, boundsF.top,
                shimmerCenter + shimmerWidth, boundsF.top,
                intArrayOf(
                    Color.TRANSPARENT,
                    Color.argb(0, 255, 255, 255),
                    Color.argb(28, 255, 255, 255),
                    Color.argb(10, ar, ag, ab),
                    Color.TRANSPARENT
                ), floatArrayOf(0f, 0.32f, 0.52f, 0.68f, 1f), Shader.TileMode.CLAMP
            )
            canvas.drawRect(boundsF.left - boundsF.height(), boundsF.top,
                boundsF.right + boundsF.height(), boundsF.bottom, reflection)
            canvas.restore()

            // A thin top lip and a displaced-looking lower caustic complete the lens thickness.
            reflection.shader = LinearGradient(
                boundsF.left + radius, boundsF.top + dp(1f),
                boundsF.right - radius, boundsF.top + dp(1f),
                intArrayOf(Color.TRANSPARENT, Color.argb(72, 255, 255, 255), Color.argb(25, 238, 255, 255), Color.TRANSPARENT),
                floatArrayOf(0f, 0.27f, 0.70f, 1f), Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(
                boundsF.left + radius, boundsF.top + dp(0.6f),
                boundsF.right - radius, boundsF.top + dp(3.4f),
                dp(2f), dp(2f), reflection
            )

            reflection.shader = LinearGradient(
                boundsF.left + radius, boundsF.bottom - dp(5f),
                boundsF.left + radius, boundsF.bottom,
                intArrayOf(Color.argb(0, 255, 255, 255), Color.argb(31, ar, ag, ab), Color.argb(11, 255, 255, 255)),
                null, Shader.TileMode.CLAMP
            )
            canvas.drawRoundRect(
                boundsF.left + radius, boundsF.bottom - dp(5f),
                boundsF.right - radius, boundsF.bottom - dp(1f),
                dp(2f), dp(2f), reflection
            )

            canvas.restoreToCount(save)
            fill.shader = null
            glow.shader = null
            reflection.shader = null
            rim.shader = null
        }

        override fun getOutline(outline: Outline) {
            outline.setRoundRect(bounds, dp(if (expanded) 34f else 26f))
        }

        override fun setAlpha(alpha: Int) {
            fill.alpha = alpha
            glow.alpha = alpha
            rim.alpha = alpha
            dispersion.alpha = alpha
            reflection.alpha = alpha
            invalidateSelf()
        }

        override fun setColorFilter(colorFilter: android.graphics.ColorFilter?) {
            fill.colorFilter = colorFilter
            glow.colorFilter = colorFilter
            rim.colorFilter = colorFilter
            dispersion.colorFilter = colorFilter
            reflection.colorFilter = colorFilter
            invalidateSelf()
        }

        @Deprecated("Deprecated in Java")
        override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
    }
}'''
s=s[:start]+new+'\n'
p.write_text(s, encoding='utf-8')
print('Updated', p, 'bytes', len(s), 'lines', s.count('\n') + 1)

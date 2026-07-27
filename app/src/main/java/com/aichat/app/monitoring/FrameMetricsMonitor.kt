package com.aichat.app.monitoring

import android.app.Application
import android.view.FrameMetrics
import android.view.Window
import android.view.WindowManager
import androidx.annotation.RequiresApi
import io.sentry.Sentry
import io.sentry.SentryEvent
import io.sentry.SentryLevel
import io.sentry.protocol.Message
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Monitors frame rendering performance on Android N+ (API 24+).
 *
 * Registers an [Window.OnFrameMetricsAvailableListener] on newly attached
 * windows and reports aggregate frame statistics to Sentry when slow
 * frames exceed a threshold ratio.
 */
@Singleton
class FrameMetricsMonitor @Inject constructor() {

    private var registered = false

    /** Total frames collected since last report. */
    private var totalFrames = 0L

    /** Frames whose total duration exceeded [SLOW_FRAME_MS]. */
    private var slowFrames = 0L

    /** Frames that missed the vsync deadline entirely (jank). */
    private var jankFrames = 0L

    companion object {
        /** Threshold in ms above which a frame is considered "slow". */
        private const val SLOW_FRAME_MS = 16L

        /** Threshold in ms above which a frame is considered "jank". */
        private const val JANK_FRAME_MS = 32L

        /** Report after this many frames collected. */
        private const val REPORT_INTERVAL = 600L

        /** Fraction of slow frames that triggers a warning event. */
        private const val SLOW_FRAME_RATIO_THRESHOLD = 0.10
    }

    /**
     * Call once during application startup. Must be called on a thread
     * with an active Looper (e.g. main thread).
     *
     * Requires API 24+. On older devices this is a no-op.
     */
    @RequiresApi(24)
    fun register(application: Application) {
        if (registered) return
        registered = true

        val listener = Window.OnFrameMetricsAvailableListener { _, frameMetrics, _ ->
            onFrameMetrics(frameMetrics)
        }

        application.registerActivityLifecycleCallbacks(object :
            android.app.Application.ActivityLifecycleCallbacks {

            override fun onActivityCreated(
                activity: android.app.Activity,
                savedInstanceState: android.os.Bundle?
            ) {
                activity.window?.addOnFrameMetricsAvailableListener(listener, android.os.Handler())
            }

            override fun onActivityStarted(activity: android.app.Activity) {}
            override fun onActivityResumed(activity: android.app.Activity) {}
            override fun onActivityPaused(activity: android.app.Activity) {}
            override fun onActivityStopped(activity: android.app.Activity) {}
            override fun onActivitySaveInstanceState(activity: android.app.Activity, outState: android.os.Bundle) {}
            override fun onActivityDestroyed(activity: android.app.Activity) {}
        })
    }

    private fun onFrameMetrics(metrics: FrameMetrics) {
        totalFrames++

        val totalDuration = metrics.getMetric(FrameMetrics.TOTAL_DURATION)
        val totalDurationMs = totalDuration / 1_000_000L

        if (totalDurationMs > JANK_FRAME_MS) {
            jankFrames++
            slowFrames++
        } else if (totalDurationMs > SLOW_FRAME_MS) {
            slowFrames++
        }

        if (totalFrames >= REPORT_INTERVAL) {
            report()
        }
    }

    private fun report() {
        if (totalFrames == 0L) return

        val slowRatio = slowFrames.toDouble() / totalFrames.toDouble()
        val jankRatio = jankFrames.toDouble() / totalFrames.toDouble()

        if (slowRatio >= SLOW_FRAME_RATIO_THRESHOLD) {
            Sentry.captureEvent(
                SentryEvent().apply {
                    level = SentryLevel.WARNING
                    message = Message().apply {
                        formatted = "FrameMetrics: slow=%.1f%% jank=%.1f%% (of %d frames)"
                            .format(slowRatio * 100, jankRatio * 100, totalFrames)
                    }
                    setTag("category", "performance")
                    setExtra("total_frames", totalFrames)
                    setExtra("slow_frames", slowFrames)
                    setExtra("jank_frames", jankFrames)
                    setExtra("slow_ratio", slowRatio)
                    setExtra("jank_ratio", jankRatio)
                }
            )
        }

        // Reset counters
        totalFrames = 0
        slowFrames = 0
        jankFrames = 0
    }
}

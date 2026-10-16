package com.aichat.app

import android.app.Application
import android.os.Build
import android.os.StrictMode
import android.os.SystemClock
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.disk.DiskCache
import coil.memory.MemoryCache
import com.aichat.app.monitoring.FrameMetricsMonitor
import dagger.hilt.android.HiltAndroidApp
import io.sentry.Sentry
import io.sentry.SentryEvent
import io.sentry.SentryLevel
import io.sentry.android.core.SentryAndroid
import io.sentry.protocol.Message
import timber.log.Timber
import javax.inject.Inject

@HiltAndroidApp
class JingApplication : Application(), ImageLoaderFactory {

    @Inject lateinit var frameMetricsMonitor: FrameMetricsMonitor

    private val startRealtimeMs: Long = SystemClock.elapsedRealtime()

    override fun onCreate() {
        val createStart = SystemClock.elapsedRealtime()
        super.onCreate()

        if (BuildConfig.DEBUG) {
            Timber.plant(Timber.DebugTree())
            StrictMode.setThreadPolicy(
                StrictMode.ThreadPolicy.Builder().detectAll().penaltyLog().build()
            )
            StrictMode.setVmPolicy(
                StrictMode.VmPolicy.Builder().detectAll().penaltyLog().build()
            )
        } else {
            Timber.plant(ProductionTree())
        }

        if (BuildConfig.SENTRY_DSN.isNotBlank()) {
            SentryAndroid.init(this) { options ->
                options.dsn = BuildConfig.SENTRY_DSN
                options.isAnrEnabled = true
                options.tracesSampleRate = if (BuildConfig.DEBUG) 1.0 else 0.15
                options.isEnableUserInteractionTracing = true
            }
        }

        // Register frame metrics monitoring (API 24+)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            frameMetricsMonitor.register(this)
        }

        val createEnd = SystemClock.elapsedRealtime()
        val duration = createEnd - startRealtimeMs
        val createDuration = createEnd - createStart

        Timber.d("Startup: %d ms total (onCreate: %d ms)", duration, createDuration)

        if (duration >= SLOW_STARTUP_MS) {
            Sentry.captureEvent(
                SentryEvent().apply {
                    level = SentryLevel.WARNING
                    message = Message().apply {
                        formatted = "Slow cold start: %d ms (onCreate: %d ms)".format(duration, createDuration)
                    }
                    setTag("category", "app_startup")
                    setExtra("total_duration_ms", duration)
                    setExtra("oncreate_duration_ms", createDuration)
                }
            )
        }
    }

    override fun newImageLoader(): ImageLoader = ImageLoader.Builder(this)
        .memoryCache {
            MemoryCache.Builder(this).maxSizePercent(0.20).build()
        }
        .diskCache {
            DiskCache.Builder()
                .directory(cacheDir.resolve("image_cache"))
                .maxSizePercent(0.03)
                .build()
        }
        .respectCacheHeaders(true)
        .build()

    companion object {
        /** Startup durations above this threshold (ms) are reported to Sentry. */
        private const val SLOW_STARTUP_MS = 3_000L
    }

    private class ProductionTree : Timber.Tree() {
        override fun isLoggable(tag: String?, priority: Int): Boolean =
            priority >= android.util.Log.WARN

        override fun log(priority: Int, tag: String?, message: String, t: Throwable?) {
            if (t != null) io.sentry.Sentry.captureException(t)
            else io.sentry.Sentry.addBreadcrumb("${tag.orEmpty()}: $message")
        }
    }
}

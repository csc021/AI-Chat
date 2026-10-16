package com.aichat.app.monitoring

import io.sentry.Breadcrumb
import io.sentry.Sentry
import io.sentry.SpanStatus
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AppTelemetry @Inject constructor() {
    fun event(name: String, data: Map<String, Any?> = emptyMap()) {
        val breadcrumb = Breadcrumb().apply {
            category = "business"
            message = name
            data.filterValues { it != null }.forEach { (key, value) -> setData(key, value!!) }
        }
        Sentry.addBreadcrumb(breadcrumb)
    }

    inline fun <T> trace(operation: String, description: String, block: () -> T): T {
        val transaction = Sentry.startTransaction(description, operation)
        return try {
            block().also { transaction.status = SpanStatus.OK }
        } catch (error: Throwable) {
            transaction.throwable = error
            transaction.status = SpanStatus.INTERNAL_ERROR
            throw error
        } finally {
            transaction.finish()
        }
    }

    /**
     * Tracks network request latency in milliseconds.
     *
     * Records a breadcrumb with the endpoint and duration, and reports slow
     * requests (>= [SLOW_REQUEST_MS]) as a Sentry warning event for
     * proactive performance alerting.
     *
     * @param endpoint human-readable identifier of the API call (e.g. "GET /user/me")
     * @param durationMs round-trip time in milliseconds
     * @param success whether the request succeeded (2xx)
     */
    fun trackNetworkLatency(endpoint: String, durationMs: Long, success: Boolean = true) {
        val breadcrumb = Breadcrumb().apply {
            category = "network"
            message = endpoint
            setData("duration_ms", durationMs)
            setData("success", success)
        }
        Sentry.addBreadcrumb(breadcrumb)

        if (durationMs >= SLOW_REQUEST_MS) {
            Sentry.captureEvent(
                io.sentry.SentryEvent().apply {
                    level = if (success) io.sentry.SentryLevel.WARNING else io.sentry.SentryLevel.ERROR
                    message = io.sentry.protocol.Message().apply {
                        formatted = "Slow request: %s (%d ms)".format(endpoint, durationMs)
                    }
                    setTag("category", "network")
                    setExtra("endpoint", endpoint)
                    setExtra("duration_ms", durationMs)
                    setExtra("success", success)
                }
            )
        }
    }

    companion object {
        /** Requests taking longer than this are logged as slow. */
        private const val SLOW_REQUEST_MS = 2_000L
    }
}

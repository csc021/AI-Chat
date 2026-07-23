package com.aichat.app.data.repository

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class ApiExceptionTest {
    private val fallback: (Int?, String) -> String = { _, raw -> "fallback:$raw" }

    @Test
    fun `top level v2 chat error retains structured fields`() {
        val error = parseApiException(
            503,
            """{"type":"chat_error","version":2,"request_id":"req-1","code":"QUEUE_UNAVAILABLE","message":"queue down","retryable":true}""",
            fallback
        )

        assertEquals(503, error.httpStatus)
        assertEquals("QUEUE_UNAVAILABLE", error.errorCode)
        assertEquals("queue down", error.message)
        assertEquals("req-1", error.requestId)
        assertEquals(true, error.retryable)
    }

    @Test
    fun `nested FastAPI detail object remains compatible`() {
        val error = parseApiException(
            400,
            """{"detail":{"type":"chat_error","code":"BAD_PERSONA","message":"bad persona","retryable":false}}""",
            fallback
        )

        assertEquals("BAD_PERSONA", error.errorCode)
        assertEquals("bad persona", error.message)
        assertFalse(error.retryable ?: true)
    }

    @Test
    fun `legacy string detail is used as message`() {
        val error = parseApiException(400, """{"detail":"invalid config"}""", fallback)
        assertEquals("invalid config", error.message)
    }
}

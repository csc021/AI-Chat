package com.aichat.app.chat

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatWebSocketBackoffTest {
    @Test
    fun backoffGrowsExponentiallyAndCapsAtSixtySeconds() {
        assertEquals(500L..1_000L, reconnectDelayRange(1))
        assertEquals(1_000L..2_000L, reconnectDelayRange(2))
        assertEquals(4_000L..8_000L, reconnectDelayRange(4))
        assertEquals(30_000L..60_000L, reconnectDelayRange(10))
        assertTrue(reconnectDelayRange(20).last <= 60_000L)
    }
}

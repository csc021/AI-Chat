package com.aichat.app.domain.chat

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatRequestTrackerTest {
    private fun request(id: String) = ActiveChatRequest(
        clientMessageId = id,
        personaId = 1,
        apiConfigSnapshot = ChatApiConfigSnapshot("zhipu", null, null, null)
    )

    @Test
    fun `wrong id and duplicate terminal cannot complete current request`() {
        val tracker = ChatRequestTracker()
        assertTrue(tracker.register(request("a")))
        assertNull(tracker.acknowledge("b", null, 1, 2))
        assertNull(tracker.complete("b", ChatRequestOutcome.Sent))

        assertNotNull(tracker.complete("a", ChatRequestOutcome.Sent))
        assertNull(tracker.complete("a", ChatRequestOutcome.Failed("LATE", "late")))
        assertFalse(tracker.isBusy())
    }

    @Test
    fun `timeout token belongs to client id and generation`() {
        val tracker = ChatRequestTracker()
        tracker.register(request("a"))
        tracker.register(request("b"))
        val first = tracker.armTimeout("a", ChatTimeoutKind.ACK)!!
        val replacement = tracker.armTimeout("a", ChatTimeoutKind.ACK)!!
        val other = tracker.armTimeout("b", ChatTimeoutKind.ACK)!!

        assertFalse(tracker.consumeTimeout("a", ChatTimeoutKind.ACK, first))
        assertFalse(tracker.consumeTimeout("a", ChatTimeoutKind.ACK, other))
        assertTrue(tracker.consumeTimeout("a", ChatTimeoutKind.ACK, replacement))
        assertTrue(tracker.consumeTimeout("b", ChatTimeoutKind.ACK, other))
        tracker.complete("a", ChatRequestOutcome.Sent)
        tracker.complete("b", ChatRequestOutcome.Sent)
    }

    @Test
    fun `ack and chunk prohibit HTTP resend`() {
        val tracker = ChatRequestTracker()
        tracker.register(request("a"))
        assertEquals(
            ChatRecoveryDecision.RECONCILE_THEN_RESEND,
            recoveryDecision(tracker.snapshot("a")!!)
        )

        tracker.acknowledge("a", "r", 10, 11)
        assertEquals(ChatRecoveryDecision.RECONCILE_ONLY, recoveryDecision(tracker.snapshot("a")!!))
        tracker.complete("a", ChatRequestOutcome.Sent)

        tracker.register(request("b"))
        tracker.markChunk("b")
        assertEquals(ChatRecoveryDecision.RECONCILE_ONLY, recoveryDecision(tracker.snapshot("b")!!))
        tracker.complete("b", ChatRequestOutcome.Sent)
    }

    @Test
    fun `request id without positive user message id is not an ack`() {
        val tracker = ChatRequestTracker()
        tracker.register(request("a"))

        assertNull(tracker.acknowledge("a", "request-1", 9, null))
        assertNull(tracker.snapshot("a")!!.ackUserMessageId)
        assertEquals(ChatRequestPhase.QUEUED, tracker.snapshot("a")!!.phase)
        tracker.complete("a", ChatRequestOutcome.Failed("RATE_LIMITED", "limited"))
    }

    @Test
    fun `queued generating and unknown status keep reconciliation active`() {
        assertTrue(shouldKeepReconciling("queued"))
        assertTrue(shouldKeepReconciling("generating"))
        assertTrue(shouldKeepReconciling(null))
        assertFalse(shouldKeepReconciling("sent"))
        assertFalse(shouldKeepReconciling("failed"))
    }

    @Test
    fun `post failure completes only after durable lookup confirms not found`() {
        assertEquals(
            HttpPostFailureDecision.COMPLETE_WITH_POST_ERROR,
            httpPostFailureDecision(404)
        )
        assertEquals(HttpPostFailureDecision.KEEP_RECONCILING, httpPostFailureDecision(503))
        assertEquals(HttpPostFailureDecision.KEEP_RECONCILING, httpPostFailureDecision(null))
    }
}

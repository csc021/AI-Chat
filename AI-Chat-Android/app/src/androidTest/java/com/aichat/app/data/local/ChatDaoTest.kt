package com.aichat.app.data.local

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ChatDaoTest {
    private lateinit var database: AppDatabase
    private lateinit var dao: ChatDao

    @Before
    fun setUp() {
        database = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext<Context>(),
            AppDatabase::class.java
        ).allowMainThreadQueries().build()
        dao = database.chatDao()
    }

    @After
    fun tearDown() {
        database.close()
    }

    @Test
    fun generationFailureAfterAckPreservesServerIdAndDeliveryStatus() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 0,
                clientMessageId = "client-1",
                role = "user",
                content = "hello",
                status = "sending",
                replyStatus = "queued"
            )
        )

        dao.markMessageAcked("client-1", serverId = 42, requestId = "request-1")
        dao.markReplyFailed("client-1", "LLM_TIMEOUT", "模型请求超时")
        dao.markMessageDeliveryFailed("client-1", "LATE_TRANSPORT", "late")

        val stored = dao.getMessagesSnapshot(0).single()
        assertEquals("sent", stored.status)
        assertEquals(42, stored.serverId)
        assertEquals("request-1", stored.requestId)
        assertEquals("failed", stored.replyStatus)
        assertEquals("LLM_TIMEOUT", stored.replyErrorCode)
        assertNotNull(stored.replyErrorMessage)
    }

    @Test
    fun preAckFailureCannotBeReversedByLateAck() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 0,
                clientMessageId = "client-2",
                role = "user",
                content = "hello",
                status = "sending",
                replyStatus = "queued"
            )
        )

        dao.markMessageDeliveryFailed("client-2", "RATE_LIMITED", "请求过于频繁")
        dao.markReplyFailed("client-2", "RATE_LIMITED", "请求过于频繁")
        dao.markMessageAcked("client-2", serverId = 99, requestId = "late-request")

        val stored = dao.getMessagesSnapshot(0).single()
        assertEquals("failed", stored.status)
        assertEquals("failed", stored.replyStatus)
        assertEquals(null, stored.serverId)
        assertEquals("RATE_LIMITED", stored.replyErrorCode)
    }

    // ═══════ upsertMessage inserts new and updates existing ═══════
    @Test
    fun upsertMessageInsertsNewAndUpdatesExisting() = runBlocking {
        // Insert a new message
        val localId1 = dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 1,
                clientMessageId = "client-upsert-1",
                role = "user",
                content = "original content",
                status = "sending"
            )
        )
        assertTrue("Insert should return a valid localId", localId1 > 0)

        // Update the same message by providing the same localId
        val localId2 = dao.upsertMessage(
            LocalMessageEntity(
                localId = localId1,
                sessionId = 1,
                clientMessageId = "client-upsert-1",
                role = "user",
                content = "updated content",
                status = "sent"
            )
        )
        assertEquals("Upsert with same localId should return the same id", localId1, localId2)

        val stored = dao.getMessagesSnapshot(1).single()
        assertEquals("updated content", stored.content)
        assertEquals("sent", stored.status)
        assertEquals("client-upsert-1", stored.clientMessageId)
    }

    // ═══════ deleteMessagesForSession removes correct messages ═══════
    @Test
    fun deleteMessagesBySessionIdRemovesCorrectMessages() = runBlocking {
        // Insert messages into two different sessions
        dao.upsertMessages(
            listOf(
                LocalMessageEntity(sessionId = 10, role = "user", content = "msg-a1"),
                LocalMessageEntity(sessionId = 10, role = "assistant", content = "msg-a2"),
                LocalMessageEntity(sessionId = 20, role = "user", content = "msg-b1"),
                LocalMessageEntity(sessionId = 20, role = "assistant", content = "msg-b2"),
            )
        )

        // Delete messages from session 10
        dao.deleteMessagesForSession(10)

        val remaining = dao.getMessagesSnapshot(20)
        assertEquals("Session 20 messages should remain", 2, remaining.size)
        assertEquals("msg-b1", remaining[0].content)
        assertEquals("msg-b2", remaining[1].content)

        val deleted = dao.getMessagesSnapshot(10)
        assertTrue("Session 10 messages should be empty", deleted.isEmpty())
    }

    // ═══════ getMessagesSnapshot returns ordered messages ═══════
    @Test
    fun getMessagesBySessionIdReturnsOrderedMessages() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(sessionId = 5, role = "user", content = "first",
                clientMessageId = "c-1")
        )
        dao.upsertMessage(
            LocalMessageEntity(sessionId = 5, role = "assistant", content = "second",
                clientMessageId = "c-2")
        )
        dao.upsertMessage(
            LocalMessageEntity(sessionId = 5, role = "user", content = "third",
                clientMessageId = "c-3")
        )

        val messages = dao.getMessagesSnapshot(5)
        assertEquals(3, messages.size)
        assertEquals("first", messages[0].content)
        assertEquals("second", messages[1].content)
        assertEquals("third", messages[2].content)
        // Verify order is by localId ASC (insertion order)
        assertTrue(messages[0].localId < messages[1].localId)
        assertTrue(messages[1].localId < messages[2].localId)
    }

    // ═══════ markMessageAcked updates status and serverId ═══════
    @Test
    fun markMessageAckedUpdatesAckFields() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 3,
                clientMessageId = "client-ack",
                role = "user",
                content = "ack me",
                status = "sending",
                replyStatus = "queued"
            )
        )

        dao.markMessageAcked("client-ack", serverId = 77, requestId = "req-xyz")
        val stored = dao.getMessagesSnapshot(3).single()
        assertEquals("sent", stored.status)
        assertEquals(77, stored.serverId)
        assertEquals("req-xyz", stored.requestId)
        assertEquals("generating", stored.replyStatus)
    }

    // ═══════ markReplySent updates reply status ═══════
    @Test
    fun markReplySentUpdatesReplyStatus() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 4,
                clientMessageId = "client-reply",
                role = "user",
                content = "generate reply",
                status = "sent",
                replyStatus = "generating"
            )
        )

        dao.markReplySent("client-reply")
        val stored = dao.getMessagesSnapshot(4).single()
        assertEquals("sent", stored.replyStatus)
        assertEquals(null, stored.replyErrorCode)
        assertEquals(null, stored.replyErrorMessage)
    }

    // ═══════ upsertReply creates or updates assistant reply ═══════
    @Test
    fun upsertReplyCreatesAssistantMessage() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 6,
                clientMessageId = "client-for-reply",
                role = "user",
                content = "user message",
                status = "sending",
                replyStatus = "queued"
            )
        )

        // Upsert a reply linked to the user message
        val replyId = dao.upsertReply(
            "client-for-reply",
            LocalMessageEntity(
                sessionId = 6,
                role = "assistant",
                content = "AI response",
                status = "sent"
            )
        )
        assertTrue("Reply should have a valid localId", replyId > 0)

        val messages = dao.getMessagesSnapshot(6)
        assertEquals(2, messages.size)
        val reply = messages[1]
        assertEquals("assistant", reply.role)
        assertEquals("AI response", reply.content)
        assertEquals("sent", reply.status)
        assertEquals("client-for-reply", reply.replyToClientMessageId)
    }

    // ═══════ rebindMessageSession updates session binding ═══════
    @Test
    fun rebindMessageSessionUpdatesSessionId() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 0,
                clientMessageId = "client-rebind",
                role = "user",
                content = "rebind test",
                status = "sent"
            )
        )

        dao.rebindMessageSession("client-rebind", 99)
        val stored = dao.getMessagesSnapshot(99).single()
        assertEquals("client-rebind", stored.clientMessageId)
        assertEquals("rebind test", stored.content)
    }

    // ═══════ updateMessageContentByServerId updates content ═══════
    @Test
    fun updateMessageContentByServerIdUpdatesContent() = runBlocking {
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 7,
                serverId = 500,
                role = "assistant",
                content = "original content",
                status = "sent"
            )
        )

        dao.updateMessageContentByServerId(
            serverId = 500,
            content = "modified content",
            updatedAtMillis = 9999L
        )
        val stored = dao.getMessagesSnapshot(7).single()
        assertEquals("modified content", stored.content)
    }

    // ═══════ markStaleSendingMessages marks old sending messages as failed ═══════
    @Test
    fun markStaleSendingMessagesUpdatesOldEntries() = runBlocking {
        val now = System.currentTimeMillis()
        // Insert a message with an old timestamp
        dao.upsertMessage(
            LocalMessageEntity(
                sessionId = 8,
                clientMessageId = "client-stale",
                role = "user",
                content = "stale message",
                status = "sending",
                updatedAtMillis = now - 200_000 // old
            )
        )

        dao.markStaleSendingMessages(
            cutoffMillis = now - 120_000,
            status = "failed"
        )
        val stored = dao.getMessagesSnapshot(8).single()
        assertEquals("failed", stored.status)
    }
}

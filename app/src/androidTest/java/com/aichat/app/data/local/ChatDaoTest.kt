package com.aichat.app.data.local

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.io.Closeable
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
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
        (database as Closeable).close()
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
}

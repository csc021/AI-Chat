package com.aichat.app.chat

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatWsEventTest {
    @Test
    fun `done parses v2 correlation fields`() {
        val event = ChatWsEvent.parse(
            """{"type":"chat_done","version":2,"request_id":"req-1","client_message_id":"client-1","session_id":7,"user_message_id":8,"message_id":9,"content":"ok","message_type":"image","media_url":"/static/a.jpg"}"""
        ) as ChatWsEvent.Done

        assertEquals("req-1", event.requestId)
        assertEquals("client-1", event.clientMessageId)
        assertEquals(7, event.sessionId)
        assertEquals(8, event.userMessageId)
        assertEquals(9, event.messageId)
        assertEquals("image", event.messageType)
    }

    @Test
    fun `json null stays null instead of string null`() {
        val event = ChatWsEvent.parse(
            """{"type":"chat_error","request_id":null,"client_message_id":null,"session_id":null,"user_message_id":null,"code":"LLM_TIMEOUT","message":"timeout","retryable":true}"""
        ) as ChatWsEvent.Error

        assertNull(event.requestId)
        assertNull(event.clientMessageId)
        assertNull(event.sessionId)
        assertTrue(event.retryable)
    }

    @Test
    fun `legacy error aliases remain readable`() {
        val event = ChatWsEvent.parse(
            """{"type":"error","error_code":"SERVER_ERROR","content":"failed"}"""
        ) as ChatWsEvent.Error

        assertEquals("SERVER_ERROR", event.code)
        assertEquals("failed", event.message)
    }

    @Test
    fun `malformed json is ignored`() {
        assertNull(ChatWsEvent.parse("not-json"))
    }
}

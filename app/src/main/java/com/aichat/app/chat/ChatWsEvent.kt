package com.aichat.app.chat

import org.json.JSONObject

sealed interface ChatWsEvent {
    data class Connected(val sessionId: Int) : ChatWsEvent
    data class SessionCreated(val sessionId: Int) : ChatWsEvent
    data class MessageAck(
        val requestId: String?,
        val clientMessageId: String?,
        val userMessageId: Int?,
        val sessionId: Int?,
        val queueId: String?,
        val status: String
    ) : ChatWsEvent
    data class Chunk(
        val requestId: String?,
        val clientMessageId: String?,
        val sessionId: Int?,
        val userMessageId: Int?,
        val delta: String,
        val index: Int
    ) : ChatWsEvent
    data class Done(
        val requestId: String?,
        val clientMessageId: String?,
        val userMessageId: Int?,
        val messageId: Int?,
        val sessionId: Int?,
        val totalChunks: Int,
        val content: String?,
        val messageType: String,
        val mediaUrl: String?
    ) : ChatWsEvent
    data class TransferUpdated(val messageId: Int, val sessionId: Int?, val content: String) : ChatWsEvent
    data class ActiveMessage(
        val messageId: Int,
        val personaId: Int,
        val content: String,
        val triggerType: String,
        val sessionId: Int?,
        val chatMessageId: Int?
    ) : ChatWsEvent
    data class Error(
        val requestId: String?,
        val clientMessageId: String?,
        val sessionId: Int?,
        val userMessageId: Int?,
        val code: String,
        val message: String,
        val retryable: Boolean
    ) : ChatWsEvent
    data object Pong : ChatWsEvent

    companion object {
        fun parse(text: String): ChatWsEvent? {
            val json = runCatching { JSONObject(text) }.getOrNull() ?: return null
            return when (json.optString("type")) {
                "connected" -> Connected(json.nullableInt("session_id") ?: 0)
                "session" -> SessionCreated(json.nullableInt("session_id") ?: 0)
                "message_ack" -> MessageAck(
                    requestId = json.nullableString("request_id"),
                    clientMessageId = json.nullableString("client_message_id"),
                    userMessageId = json.nullableInt("user_message_id") ?: json.nullableInt("message_id"),
                    sessionId = json.nullableInt("session_id"),
                    queueId = json.nullableString("queue_id"),
                    status = json.nullableString("status") ?: "queued"
                )
                "chunk" -> Chunk(
                    requestId = json.nullableString("request_id"),
                    clientMessageId = json.nullableString("client_message_id"),
                    sessionId = json.nullableInt("session_id"),
                    userMessageId = json.nullableInt("user_message_id"),
                    delta = json.nullableString("delta").orEmpty(),
                    index = json.optInt("index", 0)
                )
                "done", "chat_done" -> Done(
                    requestId = json.nullableString("request_id"),
                    clientMessageId = json.nullableString("client_message_id"),
                    userMessageId = json.nullableInt("user_message_id"),
                    messageId = json.nullableInt("message_id"),
                    sessionId = json.nullableInt("session_id"),
                    totalChunks = json.optInt("total_chunks", 0),
                    content = json.nullableString("content"),
                    messageType = json.nullableString("message_type") ?: "text",
                    mediaUrl = json.nullableString("media_url")
                )
                "transfer_updated" -> TransferUpdated(
                    messageId = json.optInt("message_id", 0),
                    sessionId = json.nullableInt("session_id"),
                    content = json.nullableString("content").orEmpty()
                )
                "active_message" -> ActiveMessage(
                    messageId = json.optInt("message_id", 0),
                    personaId = json.optInt("persona_id", 0),
                    content = json.optString("content", ""),
                    triggerType = json.optString("trigger_type", "active"),
                    sessionId = json.nullableInt("session_id"),
                    chatMessageId = json.nullableInt("chat_message_id")
                )
                "error", "chat_error" -> Error(
                    requestId = json.nullableString("request_id"),
                    clientMessageId = json.nullableString("client_message_id"),
                    sessionId = json.nullableInt("session_id"),
                    userMessageId = json.nullableInt("user_message_id"),
                    code = json.nullableString("code")
                        ?: json.nullableString("error_code")
                        ?: "SERVER_ERROR",
                    message = json.nullableString("message")
                        ?: json.nullableString("content")
                        ?: "服务异常",
                    retryable = json.optBoolean("retryable", false)
                )
                "pong" -> Pong
                else -> null
            }
        }

        private fun JSONObject.nullableString(name: String): String? {
            if (!has(name) || isNull(name)) return null
            return optString(name).takeIf { it.isNotBlank() && it != "null" }
        }

        private fun JSONObject.nullableInt(name: String): Int? {
            if (!has(name) || isNull(name)) return null
            return optInt(name)
        }
    }
}

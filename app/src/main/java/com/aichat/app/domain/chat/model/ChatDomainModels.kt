package com.aichat.app.domain.chat.model

import androidx.compose.runtime.Immutable

/** Domain-level message status independent of transport. */
enum class MessageStatus { SENDING, SENT, FAILED, CANCELLED }

@Immutable
data class Conversation(
    val id: Int,
    val personaId: Int,
    val personaName: String,
    val title: String,
    val createdAt: String,
    val messageCount: Int = 0
)

@Immutable
data class ChatMessage(
    val role: String,
    val content: String,
    val createdAt: String? = null,
    val messageType: String = "text",
    val mediaUrl: String? = null,
    val status: MessageStatus = MessageStatus.SENT
)

enum class SendResult {
    QUEUED,          // message in WebSocket send queue
    SENT,            // server confirmed delivery
    FAILED           // permanent failure
}

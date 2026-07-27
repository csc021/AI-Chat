package com.aichat.app.domain.chat.usecase

import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.local.ChatDao
import com.aichat.app.data.local.LocalMessageEntity
import com.aichat.app.domain.chat.model.MessageStatus
import com.aichat.app.domain.chat.model.SendResult
import java.util.UUID

/** Orchestrates sending a message end-to-end: persist locally, send via WS, handle ack. */
class SendMessageUseCase(
    private val chatRepository: IChatRepository,
    private val chatDao: ChatDao
) {
    data class Params(
        val personaId: Int,
        val sessionId: Int?,
        val content: String,
        val messageType: String = "text",
        val mediaUrl: String? = null,
        val personaMode: Boolean = true,
        val roleplayMode: Boolean = false,
        val provider: String? = null,
        val apiKey: String? = null,
        val apiEndpoint: String? = null,
        val model: String? = null
    )

    data class Prepared(
        val sessionId: Int,
        val clientMessageId: String,
        val localMessageId: Long,
        val wsPayload: Map<String, Any?>
    )

    /** Save the user message to Room with status=SENDING, return client id for the WS round-trip. */
    suspend fun prepare(params: Params): Prepared {
        val clientMessageId = UUID.randomUUID().toString()
        val localId = chatDao.upsertMessage(
            LocalMessageEntity(
                sessionId = params.sessionId ?: 0,
                clientMessageId = clientMessageId,
                role = "user",
                content = params.content,
                messageType = params.messageType,
                mediaUrl = params.mediaUrl,
                status = MessageStatus.SENDING.name.lowercase(),
                replyStatus = "queued"
            )
        )
        return Prepared(
            sessionId = params.sessionId ?: 0,
            clientMessageId = clientMessageId,
            localMessageId = localId,
            wsPayload = mapOf(
                "type" to "message",
                "version" to 2,
                "client_message_id" to clientMessageId,
                "content" to params.content,
                "message_type" to params.messageType,
                "media_url" to params.mediaUrl,
                "persona_mode" to params.personaMode,
                "roleplay_mode" to params.roleplayMode,
                "persona_id" to params.personaId,
                "session_id" to params.sessionId,
                "conversation_id" to params.sessionId,
                "provider" to params.provider,
                "api_key" to params.apiKey,
                "api_endpoint" to params.apiEndpoint,
                "model" to params.model
            )
        )
    }

    /** Mark a locally-pending message as server-confirmed (sent). */
    suspend fun confirmSent(clientMessageId: String, serverMessageId: Int?, requestId: String? = null) {
        chatDao.markMessageAcked(clientMessageId, serverMessageId, requestId)
    }

    /** Mark a message that failed permanently. */
    suspend fun markDeliveryFailed(clientMessageId: String, code: String, message: String) {
        chatDao.markMessageDeliveryFailed(clientMessageId, code, message)
    }

    suspend fun markReplyFailed(clientMessageId: String, code: String, message: String) {
        chatDao.markReplyFailed(clientMessageId, code, message)
    }

    suspend fun markReplySent(clientMessageId: String) {
        chatDao.markReplySent(clientMessageId)
    }
}

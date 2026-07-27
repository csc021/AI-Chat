package com.aichat.app.viewmodel

import com.aichat.app.data.chat.local.ChatPreferenceStore
import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.model.ChatMessage
import com.aichat.app.data.model.InputAssistRequest
import com.aichat.app.domain.chat.usecase.SendMessageUseCase
import java.util.UUID
import javax.inject.Inject
import org.json.JSONObject

/** Owns message-domain preparation so the screen-facing ViewModel only coordinates state. */
class ChatMessageCoordinator @Inject constructor(
    private val sendMessageUseCase: SendMessageUseCase,
    private val repository: IChatRepository,
    private val preferences: ChatPreferenceStore,
) {
    suspend fun prepareText(state: ChatUiState): PreparedChatMessage? {
        val content = state.inputText.trim()
        if (content.isBlank()) return null
        return prepare(state, content, "text", null, state.messages + ChatMessage(role = "user", content = content))
    }

    suspend fun prepareTransfer(state: ChatUiState, amount: String, note: String): PreparedChatMessage {
        val payload = JSONObject()
            .put("transfer_id", UUID.randomUUID().toString())
            .put("amount", amount)
            .put("note", note)
            .put("status", "pending")
            .toString()
        return prepare(
            state,
            payload,
            "transfer",
            null,
            state.messages + ChatMessage(role = "user", content = payload, messageType = "transfer")
        )
    }

    suspend fun prepareMedia(
        state: ChatUiState,
        content: String,
        messageType: String,
        mediaUrl: String?,
        displayContent: String = content,
    ): PreparedChatMessage {
        return prepare(
            state,
            content,
            messageType,
            mediaUrl,
            state.messages + ChatMessage(
                role = "user",
                content = displayContent,
                messageType = messageType,
                mediaUrl = mediaUrl,
            )
        )
    }

    suspend fun requestInputAssist(state: ChatUiState, action: String) =
        repository.inputAssist(
            InputAssistRequest(
                text = state.inputText.trim(),
                action = action,
                personaId = state.personaId.takeIf { it > 0 },
                provider = preferences.apiConfig().provider,
                apiKey = preferences.apiConfig().apiKey,
                apiEndpoint = preferences.apiConfig().apiEndpoint,
                model = preferences.apiConfig().model,
            )
        )

    suspend fun acceptTransfer(messageId: Int) = repository.acceptTransfer(messageId)

    private suspend fun prepare(
        state: ChatUiState,
        content: String,
        messageType: String,
        mediaUrl: String?,
        baseMessages: List<ChatMessage>,
    ): PreparedChatMessage {
        val config = preferences.apiConfig()
        val prepared = sendMessageUseCase.prepare(
            SendMessageUseCase.Params(
                personaId = state.personaId,
                sessionId = state.currentSessionId,
                content = content,
                messageType = messageType,
                mediaUrl = mediaUrl,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                provider = config.provider,
                apiKey = config.provider?.let { config.apiKey },
                apiEndpoint = config.apiEndpoint,
                model = config.model,
            )
        )
        return PreparedChatMessage(
            pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = content,
                messageType = messageType,
                mediaUrl = mediaUrl,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = state.personaId,
                provider = config.provider,
                apiKey = config.provider?.let { config.apiKey },
                apiEndpoint = config.apiEndpoint,
                model = config.model,
            ),
            baseMessages = baseMessages,
        )
    }
}

data class PreparedChatMessage(
    val pending: PendingWsMessage,
    val baseMessages: List<ChatMessage>,
)

data class PendingWsMessage(
    val clientMessageId: String,
    val content: String,
    val messageType: String,
    val mediaUrl: String?,
    val baseMessages: List<ChatMessage>,
    val personaMode: Boolean,
    val roleplayMode: Boolean,
    val personaId: Int,
    val provider: String?,
    val apiKey: String?,
    val apiEndpoint: String?,
    val model: String?,
)

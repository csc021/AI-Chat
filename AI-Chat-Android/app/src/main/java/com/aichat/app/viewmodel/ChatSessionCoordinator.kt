package com.aichat.app.viewmodel

import com.aichat.app.data.local.ChatDao
import com.aichat.app.data.local.LocalMessageEntity
import com.aichat.app.data.local.LocalSessionEntity
import com.aichat.app.data.model.ChatMessage
import com.aichat.app.data.model.MessageItem
import com.aichat.app.data.model.SessionBrief
import com.aichat.app.domain.chat.model.MessageStatus
import com.aichat.app.domain.chat.usecase.ChatSessionUseCase
import javax.inject.Inject

/** Owns session/history synchronization between the server and Room. */
class ChatSessionCoordinator @Inject constructor(
    private val sessionUseCase: ChatSessionUseCase,
    private val chatDao: ChatDao,
) {
    suspend fun loadSessions(
        targetPersonaId: Int,
        update: ((ChatUiState) -> ChatUiState) -> Unit,
        loadLatestHistory: (Int, Int) -> Unit,
    ) {
        val cached = chatDao.getSessionsSnapshot()
        if (cached.isNotEmpty()) update { it.copy(sessions = cached.map(LocalSessionEntity::toBrief)) }
        sessionUseCase.sessions().fold(
            onSuccess = { sessions ->
                chatDao.upsertSessions(sessions.map(SessionBrief::toLocalEntity))
                update { it.copy(sessions = sessions) }
                sessions.filter { it.personaId == targetPersonaId }
                    .maxByOrNull { it.createdAt }
                    ?.let { loadLatestHistory(it.id, targetPersonaId) }
            },
            onFailure = { error ->
                if (cached.isEmpty()) update { it.copy(error = error.message) }
            },
        )
    }

    suspend fun loadHistory(
        sessionId: Int,
        targetPersonaId: Int,
        update: ((ChatUiState) -> ChatUiState) -> Unit,
    ) {
        update { it.copy(isLoading = true) }
        val cached = chatDao.getMessagesSnapshot(sessionId)
        if (cached.isNotEmpty()) {
            update {
                it.copy(
                    currentSessionId = sessionId,
                    messages = cached.map(LocalMessageEntity::toUiMessage),
                    isLoading = false,
                )
            }
        }
        sessionUseCase.detail(sessionId).fold(
            onSuccess = { detail ->
                if (detail.personaId != targetPersonaId) return@fold
                chatDao.deleteMessagesForSession(sessionId)
                chatDao.upsertMessages(detail.messages.map { it.toLocalEntity(sessionId) })
                update {
                    it.copy(
                        currentSessionId = sessionId,
                        messages = detail.messages.map { item ->
                            ChatMessage(
                                id = item.id,
                                role = item.role,
                                content = displayContentForMessage(item.messageType, item.content),
                                createdAt = item.createdAt,
                                messageType = item.messageType,
                                mediaUrl = item.mediaUrl,
                            )
                        },
                        isLoading = false,
                    )
                }
            },
            onFailure = { error ->
                update {
                    it.copy(isLoading = false, error = if (cached.isEmpty()) error.message else null)
                }
            },
        )
    }
}

private fun LocalMessageEntity.toUiMessage(): ChatMessage = ChatMessage(
    id = serverId,
    role = if (role == "ai") "assistant" else role,
    content = displayContentForMessage(messageType, content),
    createdAt = createdAt,
    messageType = messageType,
    mediaUrl = mediaUrl,
)

private fun MessageItem.toLocalEntity(sessionId: Int): LocalMessageEntity = LocalMessageEntity(
    serverId = id,
    sessionId = sessionId,
    role = role,
    content = content,
    messageType = messageType,
    mediaUrl = mediaUrl,
    status = MessageStatus.SENT.name.lowercase(),
    createdAt = createdAt,
)

private fun SessionBrief.toLocalEntity(): LocalSessionEntity = LocalSessionEntity(
    id = id,
    personaId = personaId,
    personaName = personaName,
    title = title,
    createdAt = createdAt,
    messageCount = messageCount ?: 0,
)

private fun LocalSessionEntity.toBrief(): SessionBrief = SessionBrief(
    id = id,
    personaId = personaId,
    personaName = personaName,
    title = title,
    createdAt = createdAt,
    messageCount = messageCount,
)

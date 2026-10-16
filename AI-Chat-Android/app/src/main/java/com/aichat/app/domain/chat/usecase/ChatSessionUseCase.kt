package com.aichat.app.domain.chat.usecase

import com.aichat.app.data.chat.repository.IChatRepository
import javax.inject.Inject

class ChatSessionUseCase @Inject constructor(
    private val repository: IChatRepository,
) {
    suspend fun sessions() = repository.getSessions()
    suspend fun detail(sessionId: Int) = repository.getSessionDetail(sessionId)
    suspend fun delete(sessionId: Int) = repository.deleteSession(sessionId)
}

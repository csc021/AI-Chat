package com.aichat.app.data.chat.repository

import com.aichat.app.data.model.ActiveMessageItem
import com.aichat.app.data.model.ChatRequest
import com.aichat.app.data.model.ChatJobStatusResponse
import com.aichat.app.data.model.ImageUploadResponse
import com.aichat.app.data.model.InputAssistRequest
import com.aichat.app.data.model.InputAssistResponse
import com.aichat.app.data.model.QueuedChatResponse
import com.aichat.app.data.model.SessionBrief
import com.aichat.app.data.model.SessionDetail
import com.aichat.app.data.model.TransferAcceptResponse
import com.aichat.app.data.model.VoiceOption
import com.aichat.app.data.repository.BaseRepository
import okhttp3.MultipartBody
import retrofit2.Response

interface IChatRepository {
    suspend fun sendMessage(
        personaId: Int, message: String, sessionId: Int? = null,
        clientMessageId: String? = null, personaMode: Boolean = true,
        roleplayMode: Boolean = false, apiKey: String? = null,
        provider: String? = null, apiEndpoint: String? = null,
        model: String? = null, messageType: String = "text", mediaUrl: String? = null,
    ): Result<QueuedChatResponse>
    suspend fun getSessions(): Result<List<SessionBrief>>
    suspend fun getChatJob(clientMessageId: String): Result<ChatJobStatusResponse>
    suspend fun getSessionDetail(sessionId: Int): Result<SessionDetail>
    suspend fun deleteSession(sessionId: Int): Result<Unit>
    suspend fun getPendingReply(sessionId: Int, afterMessageId: Int? = null): Result<Map<String, Any>>
    suspend fun uploadChatImage(filePart: MultipartBody.Part): Result<ImageUploadResponse>
    suspend fun uploadChatAudio(filePart: MultipartBody.Part): Result<ImageUploadResponse>
    suspend fun uploadChatVideo(filePart: MultipartBody.Part): Result<ImageUploadResponse>
    suspend fun getVoiceOptions(): Result<List<VoiceOption>>
    suspend fun acceptTransfer(messageId: Int): Result<TransferAcceptResponse>
    suspend fun inputAssist(request: InputAssistRequest): Result<InputAssistResponse>
    suspend fun getPendingMessages(): Result<List<ActiveMessageItem>>
    suspend fun markMessageRead(messageId: Int): Result<Map<String, Any>>
    suspend fun markAllMessagesRead(): Result<Map<String, Any>>
}

class ChatRepository : BaseRepository(), IChatRepository {
    override suspend fun sendMessage(
        personaId: Int,
        message: String,
        sessionId: Int?,
        clientMessageId: String?,
        personaMode: Boolean,
        roleplayMode: Boolean,
        apiKey: String?,
        provider: String?,
        apiEndpoint: String?,
        model: String?,
        messageType: String,
        mediaUrl: String?
    ): Result<QueuedChatResponse> {
        return apiCall {
            api.sendMessage(
                ChatRequest(
                    personaId = personaId,
                    sessionId = sessionId,
                    clientMessageId = clientMessageId,
                    message = message,
                    personaMode = personaMode,
                    apiKey = apiKey,
                    provider = provider,
                    apiEndpoint = apiEndpoint,
                    model = model,
                    messageType = messageType,
                    mediaUrl = mediaUrl,
                    roleplayMode = roleplayMode
                )
            )
        }
    }

    override suspend fun getSessions(): Result<List<SessionBrief>> = apiCall { api.getSessions() }

    override suspend fun getChatJob(clientMessageId: String): Result<ChatJobStatusResponse> {
        return apiCall { api.getChatJob(clientMessageId) }
    }

    override suspend fun getSessionDetail(sessionId: Int): Result<SessionDetail> {
        return apiCall { api.getSessionDetail(sessionId) }
    }

    override suspend fun deleteSession(sessionId: Int): Result<Unit> {
        return apiCall {
            val response = api.deleteSession(sessionId)
            if (response.isSuccessful) Response.success(Unit)
            else Response.error(response.code(), response.errorBody()!!)
        }
    }

    override suspend fun getPendingReply(sessionId: Int, afterMessageId: Int?): Result<Map<String, Any>> {
        return apiCall { api.getPendingReply(sessionId, afterMessageId) }
    }

    override suspend fun uploadChatImage(filePart: MultipartBody.Part): Result<ImageUploadResponse> {
        return apiCall { api.uploadChatImage(filePart) }
    }

    override suspend fun uploadChatAudio(filePart: MultipartBody.Part): Result<ImageUploadResponse> {
        return apiCall { api.uploadChatAudio(filePart) }
    }

    override suspend fun uploadChatVideo(filePart: MultipartBody.Part): Result<ImageUploadResponse> {
        return apiCall { api.uploadChatVideo(filePart) }
    }

    override suspend fun getVoiceOptions(): Result<List<VoiceOption>> {
        return apiCall { api.getVoiceOptions() }
    }

    override suspend fun acceptTransfer(messageId: Int): Result<TransferAcceptResponse> {
        return apiCall { api.acceptTransfer(messageId) }
    }

    override suspend fun inputAssist(request: InputAssistRequest): Result<InputAssistResponse> {
        return apiCall { api.inputAssist(request) }
    }

    override suspend fun getPendingMessages(): Result<List<ActiveMessageItem>> {
        return apiCall { api.getPendingMessages() }
    }

    override suspend fun markMessageRead(messageId: Int): Result<Map<String, Any>> {
        return apiCall { api.markMessageRead(messageId) }
    }

    override suspend fun markAllMessagesRead(): Result<Map<String, Any>> {
        return apiCall { api.markAllMessagesRead() }
    }
}

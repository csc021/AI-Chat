package com.aichat.app.data.model

import androidx.compose.runtime.Immutable
import com.google.gson.annotations.SerializedName

data class ChatRequest(
    @SerializedName("version") val version: Int = 2,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("session_id") val sessionId: Int? = null,
    @SerializedName("client_message_id") val clientMessageId: String? = null,
    @SerializedName("message") val message: String,
    @SerializedName("persona_mode") val personaMode: Boolean = true,
    @SerializedName("roleplay_mode") val roleplayMode: Boolean = false,
    @SerializedName("api_key") val apiKey: String? = null,
    @SerializedName("provider") val provider: String? = null,
    @SerializedName("api_endpoint") val apiEndpoint: String? = null,
    @SerializedName("model") val model: String? = null,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null
)

data class ChatResponse(
    @SerializedName("session_id") val sessionId: Int,
    @SerializedName("reply") val reply: String,
    @SerializedName("persona_name") val personaName: String,
    @SerializedName("message_id") val messageId: Int? = null,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null,
    @SerializedName("affinity_score") val affinityScore: Int? = null
)

data class QueuedChatResponse(
    @SerializedName("queue_id") val queueId: String,
    @SerializedName("request_id") val requestId: String? = null,
    @SerializedName("client_message_id") val clientMessageId: String? = null,
    @SerializedName("session_id") val sessionId: Int,
    @SerializedName("user_message_id") val userMessageId: Int,
    @SerializedName("persona_name") val personaName: String,
    @SerializedName("status") val status: String = "queued"
)

data class ChatJobStatusResponse(
    @SerializedName("version") val version: Int = 2,
    @SerializedName("request_id") val requestId: String? = null,
    @SerializedName("client_message_id") val clientMessageId: String,
    @SerializedName("session_id") val sessionId: Int? = null,
    @SerializedName("user_message_id") val userMessageId: Int? = null,
    @SerializedName("status") val status: String,
    @SerializedName("queue_id") val queueId: String? = null,
    @SerializedName("attempt_count") val attemptCount: Int = 0,
    @SerializedName("result") val result: ChatJobResult? = null,
    @SerializedName("error") val error: ChatJobError? = null
)

data class ChatJobResult(
    @SerializedName("message_id") val messageId: Int? = null,
    @SerializedName("content") val content: String = "",
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class ChatJobError(
    @SerializedName("code") val code: String = "CHAT_INTERNAL_ERROR",
    @SerializedName("message") val message: String = "回复生成失败",
    @SerializedName("retryable") val retryable: Boolean = false
)

data class ChatMessage(
    @SerializedName("id") val id: Int? = null,
    @SerializedName("role") val role: String,
    @SerializedName("content") val content: String,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null
)

@Immutable
data class SessionBrief(
    @SerializedName("id") val id: Int,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("persona_name") val personaName: String,
    @SerializedName("title") val title: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("message_count") val messageCount: Int? = null
)

data class SessionDetail(
    @SerializedName("id") val id: Int,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("persona_name") val personaName: String,
    @SerializedName("title") val title: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("messages") val messages: List<MessageItem>
)

data class MessageItem(
    @SerializedName("id") val id: Int,
    @SerializedName("role") val role: String,
    @SerializedName("content") val content: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null
)

data class ImageUploadResponse(
    @SerializedName("url") val url: String
)

data class TransferAcceptResponse(
    @SerializedName("message_id") val messageId: Int,
    @SerializedName("content") val content: String,
    @SerializedName("status") val status: String = "accepted"
)

data class InputAssistRequest(
    @SerializedName("text") val text: String,
    @SerializedName("action") val action: String,
    @SerializedName("persona_id") val personaId: Int? = null,
    @SerializedName("provider") val provider: String? = null,
    @SerializedName("api_key") val apiKey: String? = null,
    @SerializedName("api_endpoint") val apiEndpoint: String? = null,
    @SerializedName("model") val model: String? = null
)

data class InputAssistResponse(
    @SerializedName("text") val text: String
)

data class VoiceOption(
    @SerializedName("id") val id: String,
    @SerializedName("name") val name: String,
    @SerializedName("description") val description: String = ""
)

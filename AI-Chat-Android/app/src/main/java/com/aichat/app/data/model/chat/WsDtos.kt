package com.aichat.app.data.model

import androidx.compose.runtime.Immutable
import com.google.gson.annotations.SerializedName

data class WsChatRequest(
    @SerializedName("type") val type: String = "message",
    @SerializedName("version") val version: Int = 1,
    @SerializedName("client_message_id") val clientMessageId: String? = null,
    @SerializedName("content") val content: String,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null,
    @SerializedName("persona_mode") val personaMode: Boolean = true,
    @SerializedName("roleplay_mode") val roleplayMode: Boolean = false,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("provider") val provider: String? = null,
    @SerializedName("api_key") val apiKey: String? = null,
    @SerializedName("api_endpoint") val apiEndpoint: String? = null,
    @SerializedName("model") val model: String? = null
)

data class WsChatEvent(
    @SerializedName("type") val type: String,
    @SerializedName("version") val version: Int? = null,
    @SerializedName("client_message_id") val clientMessageId: String? = null,
    @SerializedName("delta") val delta: String? = null,
    @SerializedName("index") val index: Int? = null,
    @SerializedName("session_id") val sessionId: Int? = null,
    @SerializedName("message_id") val messageId: Int? = null,
    @SerializedName("total_chunks") val totalChunks: Int? = null,
    @SerializedName("affinity_score") val affinityScore: Int? = null,
    @SerializedName("code") val code: String? = null,
    @SerializedName("message") val message: String? = null
)

@Immutable
data class ActiveMessageItem(
    @SerializedName("id") val id: Int,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("content") val content: String,
    @SerializedName("trigger_type") val triggerType: String,
    @SerializedName("created_at") val createdAt: String
)

@Immutable
data class PendingMessagesResponse(
    @SerializedName("count") val count: Int
)

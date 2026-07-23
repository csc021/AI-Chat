package com.aichat.app.data.model

import com.google.gson.annotations.SerializedName

data class Persona(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("avatar") val avatar: String? = null,
    @SerializedName("persona_data") val personaData: Map<String, Any?>? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("source_type") val sourceType: String = "uploaded",
    @SerializedName("affinity_score") val affinityScore: Int? = null,
    @SerializedName("last_message") val lastMessage: LastMessage? = null,
    @SerializedName("unread_count") val unreadCount: Int = 0
)

data class LastMessage(
    @SerializedName("content") val content: String,
    @SerializedName("sender_type") val senderType: String,
    @SerializedName("message_type") val messageType: String = "text",
    @SerializedName("media_url") val mediaUrl: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class PersonaCreate(
    @SerializedName("name") val name: String,
    @SerializedName("chat_log_text") val chatLogText: String,
    @SerializedName("avatar") val avatar: String? = null
)

data class UploadPersonaResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("avatar") val avatar: String? = null,
    @SerializedName("persona_data") val personaData: Map<String, Any?>? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class PresetPersona(
    @SerializedName("id") val id: String,
    @SerializedName("name") val name: String,
    @SerializedName("avatar_label") val avatarLabel: String,
    @SerializedName("description") val description: String,
    @SerializedName("tags") val tags: List<String>
)

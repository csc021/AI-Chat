package com.aichat.app.data.model

import com.google.gson.annotations.SerializedName

data class MemoryEvent(
    @SerializedName("id") val id: Int,
    @SerializedName("persona_id") val personaId: Int,
    @SerializedName("event_type") val eventType: String,
    @SerializedName("title") val title: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("event_time") val eventTime: String? = null,
    @SerializedName("importance") val importance: Int = 3,
    @SerializedName("ai_generated") val aiGenerated: Boolean = false,
    @SerializedName("confirmed") val confirmed: Boolean = true,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String
)

data class MemoryEventRequest(
    @SerializedName("event_type") val eventType: String,
    @SerializedName("title") val title: String,
    @SerializedName("description") val description: String? = null,
    @SerializedName("importance") val importance: Int = 3,
    @SerializedName("event_time") val eventTime: String? = null
)

data class MemoryEventUpdateRequest(
    @SerializedName("event_type") val eventType: String? = null,
    @SerializedName("title") val title: String? = null,
    @SerializedName("description") val description: String? = null,
    @SerializedName("importance") val importance: Int? = null,
    @SerializedName("event_time") val eventTime: String? = null,
    @SerializedName("confirmed") val confirmed: Boolean? = null
)

package com.aichat.app.data.model

import com.google.gson.annotations.SerializedName

// ═══════════════════════════════════════════════════════════════
//  Models.kt – 共享 / 通用 DTO（未拆分到领域文件的保留在此）
//
//  领域 DTO 已拆分:
//    auth/AuthDtos.kt        – LoginRequest, RegisterRequest, AuthResponse,
//                               Forgot/Reset/ChangePassword
//    chat/ChatDtos.kt        – ChatRequest, ChatResponse, ChatMessage,
//                               SessionBrief, SessionDetail, MessageItem,
//                               ImageUploadResponse
//    chat/WsDtos.kt          – WsChatRequest, WsChatEvent, ActiveMessageItem,
//                               PendingMessagesResponse
//    persona/PersonaDtos.kt  – Persona, LastMessage, PersonaCreate,
//                               UploadPersonaResponse, PresetPersona
//    memory/MemoryDtos.kt    – MemoryEvent, MemoryEventRequest
// ═══════════════════════════════════════════════════════════════

// ==================== User ====================

data class UserProfile(
    @SerializedName("id") val id: Int,
    @SerializedName("nickname") val nickname: String,
    @SerializedName("phone") val phone: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("avatar") val avatar: String? = null,
    @SerializedName("balance") val balance: Int = 0,
    @SerializedName("total_conversations") val totalConversations: Int? = null,
    @SerializedName("days_used") val daysUsed: Int? = null
)

data class UpdateProfileRequest(
    @SerializedName("nickname") val nickname: String? = null,
    @SerializedName("avatar") val avatar: String? = null,
    @SerializedName("email") val email: String? = null
)

// ==================== Favorites ====================

data class FavoriteCreateRequest(
    @SerializedName("chat_id") val chatId: Int? = null,
    @SerializedName("message_id") val messageId: Int? = null,
    @SerializedName("content_preview") val contentPreview: String,
    @SerializedName("role") val role: String? = null,
    @SerializedName("persona_name") val personaName: String? = null
)

data class FavoriteItem(
    @SerializedName("id") val id: Int,
    @SerializedName("chat_id") val chatId: Int? = null,
    @SerializedName("message_id") val messageId: Int? = null,
    @SerializedName("content_preview") val contentPreview: String,
    @SerializedName("role") val role: String? = null,
    @SerializedName("persona_name") val personaName: String? = null,
    @SerializedName("created_at") val createdAt: String
)

// ==================== API Settings ====================

data class ProviderStatus(
    @SerializedName("name") val name: String,
    @SerializedName("model") val model: String? = null,
    @SerializedName("latency_ms") val latencyMs: Int? = null,
    @SerializedName("status") val status: String
)

data class ApiStatusResponse(
    @SerializedName("current_provider") val currentProvider: String,
    @SerializedName("model") val model: String,
    @SerializedName("providers") val providers: List<ProviderStatus>
)

data class PingRequest(
    @SerializedName("provider") val provider: String? = null,
    @SerializedName("endpoint") val endpoint: String? = null,
    @SerializedName("api_key") val apiKey: String? = null,
    @SerializedName("model") val model: String? = null
)

data class PingResponse(
    @SerializedName("provider") val provider: String,
    @SerializedName("latency_ms") val latencyMs: Int,
    @SerializedName("status") val status: String
)

data class ApiConfigRequest(
    @SerializedName("provider") val provider: String,
    @SerializedName("endpoint") val endpoint: String? = null,
    @SerializedName("api_key") val apiKey: String? = null,
    @SerializedName("model") val model: String? = null
)

// ==================== Legal ====================

data class ComplaintRequest(
    @SerializedName("reporter_name") val reporterName: String,
    @SerializedName("reporter_contact") val reporterContact: String,
    @SerializedName("infringing_content_type") val infringingContentType: String,
    @SerializedName("infringing_content_id") val infringingContentId: Int? = null,
    @SerializedName("description") val description: String,
    @SerializedName("evidence") val evidence: String? = null
)

data class ComplaintResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("status") val status: String,
    @SerializedName("message") val message: String
)

data class FeedbackRequest(
    @SerializedName("contact") val contact: String? = null,
    @SerializedName("content") val content: String
)

// ==================== Balance / Recharge ====================

data class BalanceResponse(
    @SerializedName("balance") val balance: Int
)

data class RechargeRequest(
    @SerializedName("code") val code: String
)

// ==================== Legal Content ====================

data class AgreementVersion(
    @SerializedName("agreement_type") val agreementType: String,
    @SerializedName("version") val version: String,
    @SerializedName("content") val content: String,
    @SerializedName("updated_at") val updatedAt: String
)

// ==================== Update ====================

data class UpdateCheckResponse(
    @SerializedName("has_update") val hasUpdate: Boolean,
    @SerializedName("latest_version") val latestVersion: String,
    @SerializedName("download_url") val downloadUrl: String? = null,
    @SerializedName("release_notes") val releaseNotes: String = "",
    @SerializedName("file_size") val fileSize: Int = 0,
    @SerializedName("sha256") val sha256: String? = null,
    @SerializedName("force_update") val forceUpdate: Boolean = false
)

// ==================== Generic ====================

data class ApiError(
    @SerializedName("detail") val detail: String
)

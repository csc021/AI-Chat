package com.aichat.app.data.api

import com.aichat.app.data.model.*
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.*

interface ApiService {

    // ==================== Auth ====================

    @POST("auth/login")
    suspend fun login(@Body request: LoginRequest): Response<AuthResponse>

    @POST("auth/register")
    suspend fun register(@Body request: RegisterRequest): Response<AuthResponse>

    @POST("auth/refresh")
    suspend fun refreshToken(@Body request: RefreshTokenRequest): Response<AuthResponse>

    // ==================== User ====================

    @GET("user/me")
    suspend fun getProfile(): Response<UserProfile>

    @PUT("user/me")
    suspend fun updateProfile(@Body request: UpdateProfileRequest): Response<UserProfile>

    @Multipart
    @POST("user/me/avatar")
    suspend fun uploadAvatar(@Part file: MultipartBody.Part): Response<UserProfile>

    // ==================== Persona ====================

    @GET("personas/")
    suspend fun getPersonas(): Response<List<Persona>>

    @GET("personas/{id}")
    suspend fun getPersona(@Path("id") personaId: Int): Response<Persona>

    @DELETE("personas/{id}")
    suspend fun deletePersona(@Path("id") personaId: Int): Response<ResponseBody>

    @Multipart
    @PUT("personas/{id}")
    suspend fun updatePersona(
        @Path("id") personaId: Int,
        @Part("name") name: RequestBody? = null,
        @Part avatar_file: MultipartBody.Part? = null
    ): Response<Persona>

    @Multipart
    @POST("personas/upload")
    suspend fun uploadPersona(
        @Part("name") name: RequestBody,
        @Part file: MultipartBody.Part,
        @Part("avatar") avatar: RequestBody? = null,
        @Part("consent_agreed") consentAgreed: RequestBody? = null,
        @Part avatar_file: MultipartBody.Part? = null
    ): Response<UploadPersonaResponse>

    // ==================== Chat ====================

    @POST("chat/send")
    suspend fun sendMessage(@Body request: ChatRequest): Response<QueuedChatResponse>

    @GET("chat/jobs/by-client-message-id/{client_message_id}")
    suspend fun getChatJob(
        @Path("client_message_id") clientMessageId: String
    ): Response<ChatJobStatusResponse>

    @POST("chat/messages/{message_id}/transfer/accept")
    suspend fun acceptTransfer(@Path("message_id") messageId: Int): Response<TransferAcceptResponse>

    @POST("chat/input-assist")
    suspend fun inputAssist(@Body request: InputAssistRequest): Response<InputAssistResponse>

    @Multipart
    @POST("media/images")
    suspend fun uploadChatImage(@Part file: MultipartBody.Part): Response<ImageUploadResponse>

    @Multipart
    @POST("media/audio")
    suspend fun uploadChatAudio(@Part file: MultipartBody.Part): Response<ImageUploadResponse>

    @Multipart
    @POST("media/videos")
    suspend fun uploadChatVideo(@Part file: MultipartBody.Part): Response<ImageUploadResponse>

    @GET("media/voices")
    suspend fun getVoiceOptions(): Response<List<VoiceOption>>

    @Multipart
    @POST("media/images/generate")
    suspend fun generateChatImage(@Part("prompt") prompt: RequestBody): Response<ImageUploadResponse>

    // ==================== Sessions ====================

    @GET("chat/sessions")
    suspend fun getSessions(): Response<List<SessionBrief>>

    @GET("chat/sessions/{session_id}")
    suspend fun getSessionDetail(@Path("session_id") sessionId: Int): Response<SessionDetail>

    @DELETE("chat/sessions/{session_id}")
    suspend fun deleteSession(@Path("session_id") sessionId: Int): Response<ResponseBody>

    // ==================== Preset Personas ====================

    @GET("personas/presets")
    suspend fun getPresetPersonas(): Response<List<PresetPersona>>

    @Multipart
    @POST("personas/presets/{preset_id}")
    suspend fun createFromPreset(
        @Path("preset_id") presetId: String,
        @Part("name") name: RequestBody? = null,
        @Part("gender") gender: RequestBody? = null,
        @Part("personality") personality: RequestBody? = null,
        @Part avatar_file: MultipartBody.Part? = null
    ): Response<UploadPersonaResponse>

    // ==================== Password Reset ====================

    @POST("auth/forgot-password")
    suspend fun forgotPassword(@Body request: ForgotPasswordRequest): Response<Map<String, Any>>

    @POST("auth/reset-password")
    suspend fun resetPassword(@Body request: ResetPasswordRequest): Response<Map<String, Any>>

    @PUT("user/me/password")
    suspend fun changePassword(@Body request: ChangePasswordRequest): Response<Map<String, Any>>

    @DELETE("user/me/chats")
    suspend fun deleteAllChats(): Response<Map<String, Any>>

    @DELETE("user/me")
    suspend fun deleteAccount(): Response<Map<String, Any>>

    @POST("user/me/feedback")
    suspend fun submitFeedback(@Body request: FeedbackRequest): Response<ComplaintResponse>

    // ==================== Balance / Recharge ====================

    @GET("user/me/balance")
    suspend fun getBalance(): Response<BalanceResponse>

    @POST("user/me/recharge")
    suspend fun recharge(@Body request: RechargeRequest): Response<BalanceResponse>

    // ==================== Legal ====================

    @POST("legal/complaint")
    suspend fun submitComplaint(@Body request: ComplaintRequest): Response<ComplaintResponse>

    @GET("legal/terms")
    suspend fun getTerms(): Response<AgreementVersion>

    @GET("legal/privacy")
    suspend fun getPrivacy(): Response<AgreementVersion>

    // ==================== Favorites ====================

    @POST("favorites")
    suspend fun createFavorite(@Body request: FavoriteCreateRequest): Response<FavoriteItem>

    @GET("favorites")
    suspend fun getFavorites(
        @Query("page") page: Int = 1,
        @Query("size") size: Int = 50
    ): Response<List<FavoriteItem>>

    @GET("favorites/search")
    suspend fun searchFavorites(@Query("keyword") keyword: String): Response<List<FavoriteItem>>

    @DELETE("favorites/{id}")
    suspend fun deleteFavorite(@Path("id") id: Int): Response<ResponseBody>

    // ==================== API Settings / System ====================

    @GET("system/api-status")
    suspend fun getApiStatus(): Response<ApiStatusResponse>

    @POST("system/ping")
    suspend fun pingProvider(@Body request: PingRequest): Response<PingResponse>

    @POST("system/api-config")
    suspend fun saveApiConfig(@Body request: ApiConfigRequest): Response<Map<String, Any>>

    // ==================== Memory ====================

    @GET("memory/{persona_id}")
    suspend fun getMemoryEvents(@Path("persona_id") personaId: Int): Response<List<MemoryEvent>>

    @POST("memory/{persona_id}")
    suspend fun createMemoryEvent(
        @Path("persona_id") personaId: Int,
        @Body request: MemoryEventRequest
    ): Response<MemoryEvent>

    @DELETE("memory/{event_id}")
    suspend fun deleteMemoryEvent(@Path("event_id") eventId: Int): Response<ResponseBody>

    @PUT("memory/{event_id}")
    suspend fun updateMemoryEvent(
        @Path("event_id") eventId: Int,
        @Body request: MemoryEventUpdateRequest
    ): Response<MemoryEvent>

    // ==================== Update ====================

    @GET("update/check")
    suspend fun checkUpdate(
        @Query("current_version") currentVersion: String,
        @Query("platform") platform: String = "android"
    ): Response<UpdateCheckResponse>

    // ==================== Pending Reply ====================

    @GET("chat/pending/{session_id}")
    suspend fun getPendingReply(
        @Path("session_id") sessionId: Int,
        @Query("after_message_id") afterMessageId: Int? = null
    ): Response<Map<String, Any>>

    // ==================== Active Messages ====================

    @GET("messages/pending")
    suspend fun getPendingMessages(): Response<List<ActiveMessageItem>>

    @GET("messages/pending/count")
    suspend fun getPendingMessageCount(): Response<PendingMessagesResponse>

    @POST("messages/{message_id}/read")
    suspend fun markMessageRead(@Path("message_id") messageId: Int): Response<Map<String, Any>>

    @POST("messages/read-all")
    suspend fun markAllMessagesRead(): Response<Map<String, Any>>
}

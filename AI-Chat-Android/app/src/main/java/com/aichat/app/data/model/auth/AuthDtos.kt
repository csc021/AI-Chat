package com.aichat.app.data.model

import com.google.gson.annotations.SerializedName

data class LoginRequest(
    @SerializedName("account") val account: String,
    @SerializedName("password") val password: String
)

data class RegisterRequest(
    @SerializedName("phone") val phone: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("password") val password: String,
    @SerializedName("nickname") val nickname: String
)

data class AuthResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("refresh_token") val refreshToken: String? = null,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("user") val user: UserProfile
)

data class RefreshTokenRequest(
    @SerializedName("refresh_token") val refreshToken: String
)

data class ForgotPasswordRequest(
    @SerializedName("account") val account: String
)

data class ResetPasswordRequest(
    @SerializedName("account") val account: String,
    @SerializedName("code") val code: String,
    @SerializedName("new_password") val newPassword: String
)

data class ChangePasswordRequest(
    @SerializedName("old_password") val oldPassword: String,
    @SerializedName("new_password") val newPassword: String
)

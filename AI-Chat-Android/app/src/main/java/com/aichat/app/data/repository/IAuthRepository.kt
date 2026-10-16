package com.aichat.app.data.repository

import com.aichat.app.data.model.AuthResponse

interface IAuthRepository {
    suspend fun login(account: String, password: String): Result<AuthResponse>
    suspend fun register(phone: String?, email: String?, password: String, nickname: String): Result<AuthResponse>
    suspend fun forgotPassword(account: String): Result<Map<String, Any>>
    suspend fun resetPassword(account: String, code: String, newPassword: String): Result<Map<String, Any>>
}

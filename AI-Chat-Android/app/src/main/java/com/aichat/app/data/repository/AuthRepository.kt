package com.aichat.app.data.repository

import com.aichat.app.data.model.AuthResponse
import com.aichat.app.data.model.ForgotPasswordRequest
import com.aichat.app.data.model.LoginRequest
import com.aichat.app.data.model.RegisterRequest
import com.aichat.app.data.model.ResetPasswordRequest

class AuthRepository : BaseRepository(), IAuthRepository {
    override suspend fun login(account: String, password: String): Result<AuthResponse> {
        return apiCall { api.login(LoginRequest(account, password)) }
    }

    override suspend fun register(
        phone: String?, email: String?, password: String, nickname: String
    ): Result<AuthResponse> {
        return apiCall { api.register(RegisterRequest(phone, email, password, nickname)) }
    }

    override suspend fun forgotPassword(account: String): Result<Map<String, Any>> {
        return apiCall { api.forgotPassword(ForgotPasswordRequest(account)) }
    }

    override suspend fun resetPassword(account: String, code: String, newPassword: String): Result<Map<String, Any>> {
        return apiCall { api.resetPassword(ResetPasswordRequest(account, code, newPassword)) }
    }
}

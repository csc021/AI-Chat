package com.aichat.app.data.repository

import com.aichat.app.data.model.BalanceResponse
import com.aichat.app.data.model.ChangePasswordRequest
import com.aichat.app.data.model.ComplaintResponse
import com.aichat.app.data.model.FeedbackRequest
import com.aichat.app.data.model.UpdateProfileRequest
import com.aichat.app.data.model.UserProfile
import okhttp3.MultipartBody

class UserRepository : BaseRepository(), IUserRepository {
    override suspend fun getProfile(): Result<UserProfile> {
        return apiCall { api.getProfile() }
    }

    override suspend fun updateProfile(
        nickname: String?,
        avatar: String?,
        email: String?
    ): Result<UserProfile> {
        return apiCall {
            api.updateProfile(UpdateProfileRequest(nickname, avatar, email))
        }
    }

    override suspend fun uploadAvatar(filePart: MultipartBody.Part): Result<UserProfile> {
        return apiCall { api.uploadAvatar(filePart) }
    }

    override suspend fun changePassword(oldPassword: String, newPassword: String): Result<Map<String, Any>> {
        return apiCall { api.changePassword(ChangePasswordRequest(oldPassword, newPassword)) }
    }

    override suspend fun deleteAllChats(): Result<Map<String, Any>> {
        return apiCall { api.deleteAllChats() }
    }

    override suspend fun deleteAccount(): Result<Map<String, Any>> {
        return apiCall { api.deleteAccount() }
    }

    override suspend fun submitFeedback(contact: String?, content: String): Result<ComplaintResponse> {
        return apiCall { api.submitFeedback(FeedbackRequest(contact, content)) }
    }

    override suspend fun getBalance(): Result<BalanceResponse> {
        return apiCall { api.getBalance() }
    }
}

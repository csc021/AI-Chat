package com.aichat.app.data.repository

import com.aichat.app.data.model.BalanceResponse
import com.aichat.app.data.model.ChangePasswordRequest
import com.aichat.app.data.model.ComplaintResponse
import com.aichat.app.data.model.FeedbackRequest
import com.aichat.app.data.model.RechargeRequest
import com.aichat.app.data.model.UpdateProfileRequest
import com.aichat.app.data.model.UserProfile
import okhttp3.MultipartBody

class UserRepository : BaseRepository() {
    suspend fun getProfile(): Result<UserProfile> {
        return apiCall { api.getProfile() }
    }

    suspend fun updateProfile(
        nickname: String?,
        avatar: String?,
        email: String?
    ): Result<UserProfile> {
        return apiCall {
            api.updateProfile(UpdateProfileRequest(nickname, avatar, email))
        }
    }

    suspend fun uploadAvatar(filePart: MultipartBody.Part): Result<UserProfile> {
        return apiCall { api.uploadAvatar(filePart) }
    }

    suspend fun changePassword(oldPassword: String, newPassword: String): Result<Map<String, Any>> {
        return apiCall { api.changePassword(ChangePasswordRequest(oldPassword, newPassword)) }
    }

    suspend fun deleteAllChats(): Result<Map<String, Any>> {
        return apiCall { api.deleteAllChats() }
    }

    suspend fun deleteAccount(): Result<Map<String, Any>> {
        return apiCall { api.deleteAccount() }
    }

    suspend fun submitFeedback(contact: String?, content: String): Result<ComplaintResponse> {
        return apiCall { api.submitFeedback(FeedbackRequest(contact, content)) }
    }

    suspend fun getBalance(): Result<BalanceResponse> {
        return apiCall { api.getBalance() }
    }

    suspend fun recharge(code: String): Result<BalanceResponse> {
        return apiCall { api.recharge(RechargeRequest(code)) }
    }
}

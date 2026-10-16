package com.aichat.app.data.repository

import com.aichat.app.data.model.BalanceResponse
import com.aichat.app.data.model.ComplaintResponse
import com.aichat.app.data.model.UserProfile
import okhttp3.MultipartBody

interface IUserRepository {
    suspend fun getProfile(): Result<UserProfile>
    suspend fun updateProfile(nickname: String?, avatar: String?, email: String?): Result<UserProfile>
    suspend fun uploadAvatar(filePart: MultipartBody.Part): Result<UserProfile>
    suspend fun changePassword(oldPassword: String, newPassword: String): Result<Map<String, Any>>
    suspend fun deleteAllChats(): Result<Map<String, Any>>
    suspend fun deleteAccount(): Result<Map<String, Any>>
    suspend fun submitFeedback(contact: String?, content: String): Result<ComplaintResponse>
    suspend fun getBalance(): Result<BalanceResponse>
}

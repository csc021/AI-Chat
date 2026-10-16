package com.aichat.app.data.repository

import android.content.Context
import com.aichat.app.data.session.SessionManager
import com.aichat.app.data.model.UserProfile
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class TokenManager(private val context: Context) {
    init {
        SessionManager.initialize(context)
    }

    val tokenFlow: Flow<String?> = flow {
        emit(SessionManager.getAccessTokenSync())
    }

    val phoneFlow: Flow<String?> = flow {
        emit(SessionManager.cachedPhone())
    }

    suspend fun saveToken(token: String) {
        SessionManager.saveAccessToken(token)
    }

    suspend fun saveSession(accessToken: String, refreshToken: String?, user: UserProfile) {
        SessionManager.saveSession(accessToken, refreshToken, user)
    }

    suspend fun savePhone(phone: String) {
        SessionManager.savePhone(phone)
    }

    suspend fun saveUser(user: UserProfile) {
        SessionManager.saveUser(user)
    }

    suspend fun getToken(): String? {
        return SessionManager.getAccessTokenSync()
    }

    suspend fun getUserId(): Int? = SessionManager.getUserIdSync()

    suspend fun getCachedNickname(): String {
        return SessionManager.cachedNickname()
    }

    suspend fun getCachedAvatar(): String {
        return SessionManager.cachedAvatar()
    }

    suspend fun getCachedEmail(): String {
        return SessionManager.cachedEmail()
    }

    suspend fun getCachedPhone(): String {
        return SessionManager.cachedPhone()
    }

    suspend fun clear() {
        SessionManager.clear()
    }

    suspend fun restoreToken() {
        SessionManager.initialize(context)
        SessionManager.restore()
    }
}

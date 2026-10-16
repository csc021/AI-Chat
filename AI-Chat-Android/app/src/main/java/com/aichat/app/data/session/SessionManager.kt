package com.aichat.app.data.session

import android.content.Context
import android.content.SharedPreferences
import android.util.Log
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.aichat.app.data.model.UserProfile

object SessionManager {
    private const val TAG = "SessionChain"
    private const val PREFS = "session_prefs"
    private const val KEY_ACCESS_TOKEN = "access_token"
    private const val KEY_REFRESH_TOKEN = "refresh_token"
    private const val KEY_USER_ID = "user_id"
    private const val KEY_NICKNAME = "nickname"
    private const val KEY_PHONE = "phone"
    private const val KEY_EMAIL = "email"
    private const val KEY_AVATAR = "avatar"

    @Volatile private var prefs: SharedPreferences? = null
    @Volatile private var accessToken: String? = null
    @Volatile private var refreshToken: String? = null
    @Volatile private var userId: Int? = null
    @Volatile private var restored = false

    fun initialize(context: Context) {
        if (prefs != null) return
        synchronized(this) {
            if (prefs == null) {
                val appContext = context.applicationContext
                prefs = runCatching {
                    val masterKey = MasterKey.Builder(appContext)
                        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                        .build()
                    EncryptedSharedPreferences.create(
                        appContext,
                        PREFS,
                        masterKey,
                        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
                    )
                }.getOrElse {
                    appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                }
                restore()
            }
        }
    }

    fun restore(): Boolean {
        val p = prefs ?: return false
        accessToken = p.getString(KEY_ACCESS_TOKEN, null)
        refreshToken = p.getString(KEY_REFRESH_TOKEN, null)
        userId = p.getInt(KEY_USER_ID, 0).takeIf { it > 0 }
        restored = true
        Log.d(TAG, "session restored hasAccess=${!accessToken.isNullOrBlank()} hasRefresh=${!refreshToken.isNullOrBlank()} userId=${userId ?: 0}")
        return !accessToken.isNullOrBlank()
    }

    fun saveSession(access: String, refresh: String?, user: UserProfile) {
        accessToken = access
        refreshToken = refresh
        userId = user.id
        prefs?.edit()
            ?.putString(KEY_ACCESS_TOKEN, access)
            ?.putString(KEY_REFRESH_TOKEN, refresh.orEmpty())
            ?.putInt(KEY_USER_ID, user.id)
            ?.putString(KEY_NICKNAME, user.nickname)
            ?.putString(KEY_PHONE, user.phone.orEmpty())
            ?.putString(KEY_EMAIL, user.email.orEmpty())
            ?.putString(KEY_AVATAR, user.avatar.orEmpty())
            ?.apply()
        Log.d(TAG, "session saved hasAccess=${access.isNotBlank()} hasRefresh=${!refresh.isNullOrBlank()} userId=${user.id}")
    }

    fun saveAccessToken(access: String, refresh: String? = refreshToken) {
        accessToken = access
        refreshToken = refresh
        prefs?.edit()
            ?.putString(KEY_ACCESS_TOKEN, access)
            ?.putString(KEY_REFRESH_TOKEN, refresh.orEmpty())
            ?.apply()
        Log.d(TAG, "token refreshed hasAccess=${access.isNotBlank()} hasRefresh=${!refresh.isNullOrBlank()}")
    }

    fun saveUser(user: UserProfile) {
        userId = user.id
        prefs?.edit()
            ?.putInt(KEY_USER_ID, user.id)
            ?.putString(KEY_NICKNAME, user.nickname)
            ?.putString(KEY_PHONE, user.phone.orEmpty())
            ?.putString(KEY_EMAIL, user.email.orEmpty())
            ?.putString(KEY_AVATAR, user.avatar.orEmpty())
            ?.apply()
    }

    fun savePhone(phone: String) {
        prefs?.edit()?.putString(KEY_PHONE, phone)?.apply()
    }

    fun getAccessTokenSync(): String? {
        if (accessToken == null) accessToken = prefs?.getString(KEY_ACCESS_TOKEN, null)
        return accessToken
    }

    fun getRefreshTokenSync(): String? {
        if (refreshToken == null) refreshToken = prefs?.getString(KEY_REFRESH_TOKEN, null)
        return refreshToken
    }

    fun getUserIdSync(): Int? {
        if (userId == null) userId = prefs?.getInt(KEY_USER_ID, 0)?.takeIf { it > 0 }
        return userId
    }

    fun isRestored(): Boolean = restored

    fun clear() {
        accessToken = null
        refreshToken = null
        userId = null
        restored = true
        prefs?.edit()?.clear()?.apply()
        Log.d(TAG, "session cleared")
    }

    fun cachedNickname(): String = prefs?.getString(KEY_NICKNAME, "") ?: ""
    fun cachedPhone(): String = prefs?.getString(KEY_PHONE, "") ?: ""
    fun cachedEmail(): String = prefs?.getString(KEY_EMAIL, "") ?: ""
    fun cachedAvatar(): String = prefs?.getString(KEY_AVATAR, "") ?: ""
}

package com.aichat.app.core.security

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

class ApiKeyStore(context: Context) {
    private val prefs: SharedPreferences? = runCatching {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        EncryptedSharedPreferences.create(
            context,
            "secure_api_prefs",
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
    }.getOrNull()

    init {
        // Older builds used an unencrypted fallback. Never retain API keys in plaintext.
        context.getSharedPreferences("secure_api_prefs_fallback", Context.MODE_PRIVATE)
            .edit()
            .clear()
            .apply()
    }

    fun getApiKey(): String = prefs?.getString(KEY_API_KEY, "") ?: ""

    fun saveApiKey(value: String): Boolean {
        val encryptedPrefs = prefs ?: return value.isBlank()
        return encryptedPrefs.edit().putString(KEY_API_KEY, value).commit()
    }

    fun clear() {
        prefs?.edit()?.clear()?.apply()
    }

    companion object {
        private const val KEY_API_KEY = "api_key"
    }
}

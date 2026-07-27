package com.aichat.app.data.chat.local

import android.content.Context
import com.aichat.app.core.security.ApiKeyStore
import com.aichat.app.data.model.ChatMessage

data class ChatApiConfig(
    val provider: String?,
    val apiKey: String?,
    val apiEndpoint: String?,
    val model: String?
)

class ChatPreferenceStore(context: Context) {
    private val prefs = context.getSharedPreferences("chat_prefs", Context.MODE_PRIVATE)
    private val apiKeyStore = ApiKeyStore(context)

    fun backgroundColor(): Int = prefs.getInt("bg_color", -1)

    fun backgroundImageUri(): String = prefs.getString("bg_image_uri", "") ?: ""

    fun setBackgroundColor(color: Int) {
        prefs.edit()
            .putInt("bg_color", color)
            .remove("bg_image_uri")
            .apply()
    }

    fun setBackgroundImage(uri: String) {
        prefs.edit()
            .putString("bg_image_uri", uri)
            .remove("bg_color")
            .apply()
    }

    fun clearBackground() {
        prefs.edit().remove("bg_color").remove("bg_image_uri").apply()
    }

    fun apiConfig(): ChatApiConfig {
        val provider = prefs.getString("api_provider", null)
        val isCustom = provider == "custom"
        return ChatApiConfig(
            provider = provider,
            apiKey = if (isCustom) apiKeyStore.getApiKey().takeIf { it.isNotBlank() } else null,
            apiEndpoint = if (isCustom) {
                prefs.getString("custom_api_endpoint", "").takeIf { !it.isNullOrBlank() }
            } else {
                null
            },
            model = if (isCustom) {
                prefs.getString("custom_api_model", "").takeIf { !it.isNullOrBlank() }
            } else {
                null
            }
        )
    }

    fun savedApiSettings(): ChatApiConfig = ChatApiConfig(
        provider = prefs.getString("api_provider", "zhipu") ?: "zhipu",
        apiKey = apiKeyStore.getApiKey(),
        apiEndpoint = prefs.getString("custom_api_endpoint", "").orEmpty(),
        model = prefs.getString("custom_api_model", "").orEmpty()
    )

    fun saveApiConfig(config: ChatApiConfig): Boolean {
        val previousKey = apiKeyStore.getApiKey()
        if (!apiKeyStore.saveApiKey(config.apiKey.orEmpty())) return false
        val committed = prefs.edit()
            .putString("api_provider", config.provider ?: "zhipu")
            .putString("custom_api_endpoint", config.apiEndpoint.orEmpty())
            .putString("custom_api_model", config.model.orEmpty())
            .commit()
        if (!committed) apiKeyStore.saveApiKey(previousKey)
        return committed
    }

    fun favoriteKeys(): Set<String> {
        return prefs.getStringSet("favorite_messages", emptySet())
            ?.mapNotNull { it.substringBefore("\t").takeIf { key -> key.isNotBlank() } }
            ?.toSet()
            ?: emptySet()
    }

    @Synchronized
    fun toggleFavorite(message: ChatMessage): Set<String> {
        val key = favoriteKey(message)
        val current = prefs.getStringSet("favorite_messages", emptySet())?.toMutableSet() ?: mutableSetOf()
        val existing = current.firstOrNull { it.startsWith("$key\t") }
        if (existing != null) {
            current.remove(existing)
        } else {
            val role = message.role.replace("\t", " ")
            val content = message.content.replace("\t", " ").replace("\n", "\\n")
            current.add("$key\t$role\t$content")
        }
        prefs.edit().putStringSet("favorite_messages", current.toSet()).commit()
        return current.mapNotNull { it.substringBefore("\t").takeIf(String::isNotBlank) }.toSet()
    }

    fun notificationsEnabled(): Boolean = prefs.getBoolean("notifications_enabled", true)

    private fun favoriteKey(message: ChatMessage): String {
        return "${message.role}|${message.createdAt.orEmpty()}|${message.content.hashCode()}"
    }
}

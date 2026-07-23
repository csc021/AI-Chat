package com.aichat.app.core.network

import com.aichat.app.BuildConfig
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

class BackendUrlResolver(baseUrl: String = BuildConfig.BASE_URL) {
    private val base: HttpUrl = requireNotNull(baseUrl.toHttpUrlOrNull()) {
        "Backend base URL must be an absolute HTTP(S) URL"
    }

    fun resolve(value: String?): String? {
        val raw = value?.trim().orEmpty()
        if (raw.isEmpty()) return null
        if (raw.startsWith("content://") || raw.startsWith("file://")) return raw
        raw.toHttpUrlOrNull()?.let { absolute ->
            return absolute.takeIf { it.scheme == "http" || it.scheme == "https" }?.toString()
        }
        return base.resolve(raw)?.takeIf { it.scheme == "http" || it.scheme == "https" }?.toString()
    }

    companion object {
        private val default by lazy { BackendUrlResolver() }
        fun resolve(value: String?): String? = default.resolve(value)
    }
}

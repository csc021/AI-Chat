package com.aichat.app.data.repository

import com.aichat.app.data.api.RetrofitClient
import retrofit2.Response

abstract class BaseRepository {
    protected val api = RetrofitClient.apiService

    protected suspend fun <T> apiCall(call: suspend () -> Response<T>): Result<T> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                response.body()?.let {
                    Result.success(it)
                } ?: Result.failure(Exception("Empty response body"))
            } else {
                val errorBody = response.errorBody()?.string() ?: response.message()
                Result.failure(
                    parseApiException(response.code(), errorBody, ::toUserMessage)
                )
            }
        } catch (e: ApiException) {
            Result.failure(e)
        } catch (e: Exception) {
            Result.failure(
                ApiException(
                    httpStatus = null,
                    errorCode = null,
                    message = toUserMessage(null, e.message.orEmpty())
                )
            )
        }
    }

    protected fun toUserMessage(code: Int?, raw: String): String {
        val text = raw.trim()
        val detail = Regex("\"detail\"\\s*:\\s*\"([^\"]+)\"").find(text)?.groupValues?.getOrNull(1)
        val requestId = Regex("\"request_id\"\\s*:\\s*\"([^\"]+)\"").find(text)?.groupValues?.getOrNull(1)
        val message = detail ?: text
        fun withRequestId(value: String): String {
            return if (requestId.isNullOrBlank()) value else "$value（错误ID: $requestId）"
        }
        return when {
            message.contains("Unable to resolve host", ignoreCase = true) -> "网络连接失败，请检查网络后重试"
            message.contains("timeout", ignoreCase = true) -> "请求超时，请稍后再试"
            message.contains("AUTH_FAILED", ignoreCase = true) || code == 401 -> "登录状态已失效，请重新登录"
            code == 403 -> "当前操作没有权限"
            code == 404 -> "请求的内容不存在"
            code == 413 -> "上传文件过大"
            code == 429 -> "操作过于频繁，请稍后再试"
            code != null && code >= 500 && message.isNotBlank() && !message.startsWith("<") ->
                withRequestId(message.replace(Regex("API error\\s*\\d+\\s*:?\\s*"), ""))
            code != null && code >= 500 -> withRequestId("服务暂时不可用，请稍后再试")
            message.isNotBlank() -> message.replace(Regex("API error\\s*\\d+\\s*:?\\s*"), "")
            else -> "请求失败，请稍后再试"
        }
    }
}

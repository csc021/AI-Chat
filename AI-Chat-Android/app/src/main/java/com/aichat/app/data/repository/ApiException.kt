package com.aichat.app.data.repository

import com.google.gson.JsonObject
import com.google.gson.JsonParser

class ApiException(
    val httpStatus: Int?,
    val errorCode: String?,
    override val message: String,
    val requestId: String? = null,
    val retryable: Boolean? = null
) : Exception(message)

internal fun parseApiException(
    httpStatus: Int?,
    rawBody: String,
    fallbackMessage: (Int?, String) -> String
): ApiException {
    val raw = rawBody.trim()
    val root = runCatching { JsonParser.parseString(raw).asJsonObject }.getOrNull()
    val detail = root?.get("detail")
    val envelope = when {
        detail?.isJsonObject == true -> detail.asJsonObject
        else -> root
    }
    val detailText = detail?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isString }?.asString
    val message = envelope.stringValue("message")
        ?: envelope.stringValue("content")
        ?: envelope.stringValue("detail")
        ?: detailText
        ?: fallbackMessage(httpStatus, raw)
    return ApiException(
        httpStatus = httpStatus,
        errorCode = envelope.stringValue("code") ?: envelope.stringValue("error_code"),
        message = message,
        requestId = envelope.stringValue("request_id") ?: root.stringValue("request_id"),
        retryable = envelope.booleanValue("retryable")
    )
}

private fun JsonObject?.stringValue(name: String): String? {
    val value = this?.get(name) ?: return null
    if (!value.isJsonPrimitive || !value.asJsonPrimitive.isString) return null
    return value.asString.takeIf { it.isNotBlank() }
}

private fun JsonObject?.booleanValue(name: String): Boolean? {
    val value = this?.get(name) ?: return null
    if (!value.isJsonPrimitive || !value.asJsonPrimitive.isBoolean) return null
    return value.asBoolean
}

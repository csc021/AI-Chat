package com.aichat.app.data.repository

import com.aichat.app.data.model.ApiConfigRequest
import com.aichat.app.data.model.ApiStatusResponse
import com.aichat.app.data.model.PingRequest
import com.aichat.app.data.model.PingResponse

interface ISystemRepository {
    suspend fun getApiStatus(): Result<ApiStatusResponse>
    suspend fun pingProvider(request: PingRequest): Result<PingResponse>
    suspend fun saveApiConfig(request: ApiConfigRequest): Result<Map<String, Any>>
}

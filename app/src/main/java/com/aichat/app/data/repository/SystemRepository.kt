package com.aichat.app.data.repository

import com.aichat.app.data.model.ApiConfigRequest
import com.aichat.app.data.model.ApiStatusResponse
import com.aichat.app.data.model.PingRequest
import com.aichat.app.data.model.PingResponse

class SystemRepository : BaseRepository() {
    suspend fun getApiStatus(): Result<ApiStatusResponse> {
        return apiCall { api.getApiStatus() }
    }

    suspend fun pingProvider(request: PingRequest): Result<PingResponse> {
        return apiCall { api.pingProvider(request) }
    }

    suspend fun saveApiConfig(request: ApiConfigRequest): Result<Map<String, Any>> {
        return apiCall { api.saveApiConfig(request) }
    }
}

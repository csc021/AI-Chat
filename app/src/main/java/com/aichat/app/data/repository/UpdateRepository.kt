package com.aichat.app.data.repository

import com.aichat.app.data.model.UpdateCheckResponse

class UpdateRepository : BaseRepository(), IUpdateRepository {
    override suspend fun checkUpdate(currentVersion: String): Result<UpdateCheckResponse> {
        return apiCall { api.checkUpdate(currentVersion) }
    }
}

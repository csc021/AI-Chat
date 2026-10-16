package com.aichat.app.data.repository

import com.aichat.app.data.model.UpdateCheckResponse

interface IUpdateRepository {
    suspend fun checkUpdate(currentVersion: String): Result<UpdateCheckResponse>
}

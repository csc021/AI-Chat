package com.aichat.app.data.repository

import com.aichat.app.data.model.AgreementVersion
import com.aichat.app.data.model.ComplaintRequest
import com.aichat.app.data.model.ComplaintResponse

class LegalRepository : BaseRepository() {
    suspend fun submitComplaint(request: ComplaintRequest): Result<ComplaintResponse> {
        return apiCall { api.submitComplaint(request) }
    }

    suspend fun getTerms(): Result<AgreementVersion> {
        return apiCall { api.getTerms() }
    }

    suspend fun getPrivacy(): Result<AgreementVersion> {
        return apiCall { api.getPrivacy() }
    }
}

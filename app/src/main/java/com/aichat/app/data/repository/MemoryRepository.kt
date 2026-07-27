package com.aichat.app.data.repository

import com.aichat.app.data.model.MemoryEvent
import com.aichat.app.data.model.MemoryEventRequest
import com.aichat.app.data.model.MemoryEventUpdateRequest
import retrofit2.Response

class MemoryRepository : BaseRepository(), IMemoryRepository {
    override suspend fun getMemoryEvents(personaId: Int): Result<List<MemoryEvent>> {
        return apiCall { api.getMemoryEvents(personaId) }
    }

    override suspend fun createMemoryEvent(personaId: Int, request: MemoryEventRequest): Result<MemoryEvent> {
        return apiCall { api.createMemoryEvent(personaId, request) }
    }

    override suspend fun updateMemoryEvent(eventId: Int, request: MemoryEventUpdateRequest): Result<MemoryEvent> {
        return apiCall { api.updateMemoryEvent(eventId, request) }
    }

    override suspend fun deleteMemoryEvent(eventId: Int): Result<Unit> {
        return apiCall {
            val response = api.deleteMemoryEvent(eventId)
            if (response.isSuccessful) Response.success(Unit)
            else Response.error(response.code(), response.errorBody()!!)
        }
    }
}

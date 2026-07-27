package com.aichat.app.data.repository

import com.aichat.app.data.model.MemoryEvent
import com.aichat.app.data.model.MemoryEventRequest
import com.aichat.app.data.model.MemoryEventUpdateRequest

interface IMemoryRepository {
    suspend fun getMemoryEvents(personaId: Int): Result<List<MemoryEvent>>
    suspend fun createMemoryEvent(personaId: Int, request: MemoryEventRequest): Result<MemoryEvent>
    suspend fun updateMemoryEvent(eventId: Int, request: MemoryEventUpdateRequest): Result<MemoryEvent>
    suspend fun deleteMemoryEvent(eventId: Int): Result<Unit>
}

package com.aichat.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import com.aichat.app.data.model.MemoryEvent
import com.aichat.app.data.model.MemoryEventRequest
import com.aichat.app.data.model.MemoryEventUpdateRequest
import com.aichat.app.data.repository.MemoryRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale
import javax.inject.Inject

data class MemoryManagementUiState(
    val personaId: Int = 0,
    val personaName: String = "",
    val selectedType: String = "all",
    val events: List<MemoryEvent> = emptyList(),
    val title: String = "",
    val description: String = "",
    val eventType: String = "key_event",
    val importance: Int = 3,
    val eventTime: String = "",
    val editingEventId: Int? = null,
    val showEditor: Boolean = false,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val error: String? = null
)

@HiltViewModel
class MemoryManagementViewModel @Inject constructor(
    private val memoryRepository: MemoryRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(MemoryManagementUiState())
    val uiState: StateFlow<MemoryManagementUiState> = _uiState.asStateFlow()

    fun init(personaId: Int, personaName: String) {
        _uiState.value = _uiState.value.copy(personaId = personaId, personaName = personaName)
        load()
    }

    fun selectType(type: String) { _uiState.value = _uiState.value.copy(selectedType = type) }
    fun openEditor() { _uiState.value = _uiState.value.copy(showEditor = true, title = "", description = "", eventType = "key_event", importance = 3, eventTime = "", editingEventId = null) }
    fun edit(event: MemoryEvent) { _uiState.value = _uiState.value.copy(showEditor = true, title = event.title, description = event.description.orEmpty(), eventType = event.eventType, importance = event.importance, eventTime = event.eventTime.orEmpty(), editingEventId = event.id) }
    fun closeEditor() { _uiState.value = _uiState.value.copy(showEditor = false) }
    fun onTitleChange(value: String) { _uiState.value = _uiState.value.copy(title = value) }
    fun onDescriptionChange(value: String) { _uiState.value = _uiState.value.copy(description = value) }
    fun onEventTypeChange(value: String) { _uiState.value = _uiState.value.copy(eventType = value) }
    fun onImportanceChange(value: Int) { _uiState.value = _uiState.value.copy(importance = value.coerceIn(1, 5)) }
    fun onEventTimeChange(value: String) { _uiState.value = _uiState.value.copy(eventTime = value) }

    fun load() {
        val personaId = _uiState.value.personaId
        if (personaId <= 0) return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            memoryRepository.getMemoryEvents(personaId).fold(
                onSuccess = { items -> _uiState.value = _uiState.value.copy(events = items, isLoading = false) },
                onFailure = { e -> _uiState.value = _uiState.value.copy(isLoading = false, error = e.message) }
            )
        }
    }

    fun save() {
        val state = _uiState.value
        if (state.title.isBlank() || state.isSaving) return
        viewModelScope.launch {
            _uiState.value = state.copy(isSaving = true, error = null)
            val eventTime = normalizeEventTime(state.eventTime)
            if (eventTime == null && state.eventTime.isNotBlank()) {
                _uiState.value = _uiState.value.copy(isSaving = false, error = "提醒时间格式不正确")
                return@launch
            }
            val result = state.editingEventId?.let { eventId ->
                memoryRepository.updateMemoryEvent(
                    eventId,
                    MemoryEventUpdateRequest(
                        eventType = state.eventType,
                        title = state.title.trim(),
                        description = state.description.takeIf { it.isNotBlank() },
                        importance = state.importance,
                        eventTime = eventTime
                    )
                )
            } ?: memoryRepository.createMemoryEvent(
                state.personaId,
                MemoryEventRequest(state.eventType, state.title.trim(), state.description.takeIf { it.isNotBlank() }, state.importance, eventTime)
            )
            result.fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(showEditor = false, isSaving = false)
                    load()
                },
                onFailure = { e -> _uiState.value = _uiState.value.copy(isSaving = false, error = shortError(e, "保存记忆失败")) }
            )
        }
    }

    fun delete(event: MemoryEvent) {
        viewModelScope.launch {
            memoryRepository.deleteMemoryEvent(event.id).fold(
                onSuccess = { load() },
                onFailure = { e -> _uiState.value = _uiState.value.copy(error = e.message) }
            )
        }
    }

    fun confirmMemory(event: MemoryEvent) {
        if (_uiState.value.isSaving) return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSaving = true, error = null)
            memoryRepository.updateMemoryEvent(event.id, MemoryEventUpdateRequest(confirmed = true)).fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(
                        isSaving = false,
                        events = _uiState.value.events.map {
                            if (it.id == event.id) it.copy(confirmed = true) else it
                        }
                    )
                    load()
                },
                onFailure = { e -> _uiState.value = _uiState.value.copy(isSaving = false, error = shortError(e, "确认记忆失败")) }
            )
        }
    }

    fun rejectMemory(event: MemoryEvent) {
        viewModelScope.launch {
            memoryRepository.deleteMemoryEvent(event.id).fold(
                onSuccess = { load() },
                onFailure = { e -> _uiState.value = _uiState.value.copy(error = e.message) }
            )
        }
    }

    private fun shortError(error: Throwable, fallback: String): String {
        val message = error.message?.replace(Regex("\\s+"), " ")?.trim().orEmpty()
        if (message.isBlank() || message.startsWith("<")) return fallback
        return message.take(120)
    }

    private fun normalizeEventTime(value: String): String? {
        val input = value.trim()
        if (input.isBlank()) return null
        if (ISO_TIME_PATTERN.matches(input)) return input
        val relative = RELATIVE_TIME_PATTERN.matchEntire(input) ?: return null
        val amount = relative.groupValues[1].toIntOrNull() ?: return null
        val field = when (relative.groupValues[2]) {
            "秒" -> Calendar.SECOND
            "分钟", "分" -> Calendar.MINUTE
            "小时" -> Calendar.HOUR_OF_DAY
            "天" -> Calendar.DAY_OF_YEAR
            else -> return null
        }
        val calendar = Calendar.getInstance().apply { add(field, amount) }
        return SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US).format(calendar.time)
    }

    private companion object {
        val ISO_TIME_PATTERN = Regex("^\\d{4}-\\d{2}-\\d{2}T.+")
        val RELATIVE_TIME_PATTERN = Regex("^(\\d+)\\s*(秒|分钟|分|小时|天)$")
    }
}

package com.aichat.app.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.model.SessionBrief
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class ChatHistoryUiState(
    val sessions: List<SessionBrief> = emptyList(),
    val isLoading: Boolean = true,
    val error: String? = null,
)

@HiltViewModel
class ChatHistoryViewModel @Inject constructor(
    private val chatRepository: IChatRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(ChatHistoryUiState())
    val uiState: StateFlow<ChatHistoryUiState> = _uiState.asStateFlow()

    init {
        loadSessions()
    }

    fun loadSessions() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            chatRepository.getSessions().fold(
                onSuccess = { sessions ->
                    _uiState.value = ChatHistoryUiState(
                        sessions = sessions.sortedByDescending { it.createdAt },
                        isLoading = false,
                    )
                },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = error.message ?: "加载失败",
                    )
                },
            )
        }
    }

    fun deleteSession(sessionId: Int) {
        viewModelScope.launch {
            chatRepository.deleteSession(sessionId).fold(
                onSuccess = { loadSessions() },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(error = error.message ?: "删除失败")
                },
            )
        }
    }
}

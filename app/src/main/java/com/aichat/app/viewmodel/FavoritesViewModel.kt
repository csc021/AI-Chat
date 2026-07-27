package com.aichat.app.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject

data class FavoriteListItem(
    val key: String,
    val role: String,
    val content: String
)

data class FavoritesUiState(
    val query: String = "",
    val favorites: List<FavoriteListItem> = emptyList()
)

@HiltViewModel
class FavoritesViewModel @Inject constructor(
    application: Application,
) : AndroidViewModel(application) {
    private val prefs = application.getSharedPreferences("chat_prefs", 0)
    private val _uiState = MutableStateFlow(FavoritesUiState())
    val uiState: StateFlow<FavoritesUiState> = _uiState.asStateFlow()

    init {
        loadFavorites()
    }

    fun onQueryChange(value: String) {
        _uiState.value = _uiState.value.copy(query = value)
        loadFavorites()
    }

    fun deleteFavorite(item: FavoriteListItem) {
        val current = prefs.getStringSet("favorite_messages", emptySet())?.toMutableSet() ?: mutableSetOf()
        current.removeAll { it.startsWith("${item.key}\t") }
        prefs.edit().putStringSet("favorite_messages", current).apply()
        loadFavorites()
    }

    private fun loadFavorites() {
        val query = _uiState.value.query.trim()
        val items = prefs.getStringSet("favorite_messages", emptySet())
            ?.mapNotNull { raw ->
                val parts = raw.split("\t", limit = 3)
                if (parts.size == 3) {
                    FavoriteListItem(parts[0], parts[1], parts[2].replace("\\n", "\n"))
                } else {
                    null
                }
            }
            ?.filter { query.isBlank() || it.content.contains(query, ignoreCase = true) }
            ?.sortedBy { it.content }
            ?: emptyList()
        _uiState.value = _uiState.value.copy(favorites = items)
    }
}

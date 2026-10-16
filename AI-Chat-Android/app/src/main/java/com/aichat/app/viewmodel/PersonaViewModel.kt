package com.aichat.app.viewmodel

import android.app.Application
import android.net.Uri
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import com.aichat.app.data.model.Persona
import com.aichat.app.data.model.PresetPersona
import com.aichat.app.data.repository.PersonaRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import javax.inject.Inject

data class PersonaUiState(
    val personas: List<Persona> = emptyList(),
    val presets: List<PresetPersona> = emptyList(),
    val showPresets: Boolean = false,
    val isLoading: Boolean = false,
    val creatingPreset: Boolean = false,
    val error: String? = null,
    val navigateToChat: Persona? = null
)

@HiltViewModel
class PersonaViewModel @Inject constructor(
    application: Application,
    private val personaRepository: PersonaRepository,
) : AndroidViewModel(application) {
    private val logTag = "SessionChain"

    private val _uiState = MutableStateFlow(PersonaUiState())
    val uiState: StateFlow<PersonaUiState> = _uiState.asStateFlow()

    init {
        loadPersonas()
    }

    fun loadPersonas() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            personaRepository.getPersonas().fold(
                onSuccess = { personas ->
                    _uiState.value = _uiState.value.copy(
                        personas = personas,
                        isLoading = false,
                        error = null
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = e.message ?: "加载失败"
                    )
                }
            )
        }
    }

    fun onPersonaClicked(persona: Persona) {
        _uiState.value = _uiState.value.copy(navigateToChat = persona)
    }

    fun onNavigated() {
        _uiState.value = _uiState.value.copy(navigateToChat = null)
    }

    fun deletePersona(persona: Persona) {
        viewModelScope.launch {
            personaRepository.deletePersona(persona.id).fold(
                onSuccess = { loadPersonas() },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(error = e.message ?: "删除失败")
                }
            )
        }
    }

    fun updatePersona(persona: Persona, name: String, avatarUri: Uri?) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            val context = getApplication<Application>()
            var avatarFilePart: MultipartBody.Part? = null
            var avatarFile: File? = null
            if (avatarUri != null) {
                try {
                    val inputStream = context.contentResolver.openInputStream(avatarUri)
                    avatarFile = File(context.cacheDir, "persona_edit_${System.currentTimeMillis()}.jpg")
                    inputStream?.use { input ->
                        avatarFile.outputStream().use { output -> input.copyTo(output) }
                    }
                    avatarFilePart = MultipartBody.Part.createFormData(
                        "avatar_file",
                        avatarFile.name,
                        avatarFile.asRequestBody("image/*".toMediaTypeOrNull())
                    )
                } catch (_: Exception) {
                    avatarFilePart = null
                }
            }

            val nameBody = name.trim().takeIf { it.isNotBlank() }
                ?.toRequestBody("text/plain".toMediaTypeOrNull())
            personaRepository.updatePersona(persona.id, nameBody, avatarFilePart).fold(
                onSuccess = {
                    avatarFile?.delete()
                    loadPersonas()
                },
                onFailure = { e ->
                    avatarFile?.delete()
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message ?: "更新角色失败")
                }
            )
        }
    }

    // ============ Presets ============

    fun loadPresets() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(showPresets = true)
            personaRepository.getPresetPersonas().fold(
                onSuccess = { presets ->
                    _uiState.value = _uiState.value.copy(presets = presets)
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(error = e.message)
                }
            )
        }
    }

    fun hidePresets() {
        _uiState.value = _uiState.value.copy(showPresets = false)
    }

    fun createFromPreset(
        name: String,
        avatarUri: String,
        gender: String,
        personality: String,
        preset: PresetPersona
    ) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(creatingPreset = true)

            // Build name body
            val nameBody = name.trim().toRequestBody("text/plain".toMediaTypeOrNull())
            val genderBody = gender.trim().takeIf { it.isNotBlank() }
                ?.toRequestBody("text/plain".toMediaTypeOrNull())
            val personalityBody = personality.trim().takeIf { it.isNotBlank() }
                ?.toRequestBody("text/plain".toMediaTypeOrNull())

            // Build avatar file part from content URI (persona-specific, not user profile)
            var avatarFilePart: MultipartBody.Part? = null
            if (avatarUri.isNotBlank() && !avatarUri.startsWith("http")) {
                try {
                    val context = getApplication<Application>()
                    val uri = Uri.parse(avatarUri)
                    val inputStream = context.contentResolver.openInputStream(uri)
                    val avatarFile = File(context.cacheDir, "preset_avatar_${System.currentTimeMillis()}.jpg")
                    inputStream?.use { input ->
                        avatarFile.outputStream().use { output -> input.copyTo(output) }
                    }
                    inputStream?.close()
                    avatarFilePart = MultipartBody.Part.createFormData(
                        "avatar_file",
                        avatarFile.name,
                        avatarFile.asRequestBody("image/*".toMediaTypeOrNull())
                    )
                } catch (_: Exception) {
                    // Continue without avatar
                }
            }

            Log.d(logTag, "create persona preset request presetId=${preset.id}")
            personaRepository.createFromPreset(
                presetId = preset.id,
                name = nameBody,
                gender = genderBody,
                personality = personalityBody,
                avatarFilePart = avatarFilePart
            ).fold(
                onSuccess = { persona ->
                    Log.d(logTag, "create persona preset success personaId=${persona.id}")
                    val created = Persona(
                        id = persona.id,
                        name = persona.name,
                        personaData = persona.personaData,
                        avatar = persona.avatar,
                        createdAt = persona.createdAt,
                        sourceType = "preset"
                    )
                    _uiState.value = _uiState.value.copy(
                        personas = listOf(created) + _uiState.value.personas.filter { it.id != created.id },
                        creatingPreset = false,
                        showPresets = false,
                        error = null,
                        navigateToChat = null
                    )
                    loadPersonas()
                },
                onFailure = { e ->
                    Log.d(logTag, "create persona preset failed message=${e.message}")
                    _uiState.value = _uiState.value.copy(
                        creatingPreset = false,
                        error = e.message ?: "创建预设角色失败"
                    )
                }
            )
        }
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null)
    }
}

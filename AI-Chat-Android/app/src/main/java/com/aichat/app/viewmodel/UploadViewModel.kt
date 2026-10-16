package com.aichat.app.viewmodel

import android.app.Application
import android.net.Uri
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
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

data class UploadUiState(
    val selectedFileName: String? = null,
    val selectedUri: Uri? = null,
    val selectedAvatarUri: Uri? = null,
    val personaName: String = "",
    val consentAgreed: Boolean = false,
    val isUploading: Boolean = false,
    val uploadError: String? = null,
    val uploadSuccess: Boolean = false,
    val createdPersonaId: Int? = null
)

@HiltViewModel
class UploadViewModel @Inject constructor(
    application: Application,
    private val personaRepository: PersonaRepository,
) : AndroidViewModel(application) {
    private val logTag = "SessionChain"

    private val _uiState = MutableStateFlow(UploadUiState())
    val uiState: StateFlow<UploadUiState> = _uiState.asStateFlow()

    fun onNameChange(name: String) {
        _uiState.value = _uiState.value.copy(personaName = name, uploadError = null)
    }

    fun onConsentChange(agreed: Boolean) {
        _uiState.value = _uiState.value.copy(consentAgreed = agreed)
    }

    fun onAvatarSelected(uri: Uri) {
        _uiState.value = _uiState.value.copy(selectedAvatarUri = uri)
    }

    fun onFileSelected(uri: Uri, fileName: String) {
        val baseName = fileName.substringBeforeLast(".")
        _uiState.value = _uiState.value.copy(
            selectedUri = uri,
            selectedFileName = fileName,
            personaName = _uiState.value.personaName.ifBlank { baseName },
            uploadError = null
        )
    }

    fun uploadFile(uri: Uri) {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isUploading = true, uploadError = null)

            val context = getApplication<Application>()
            val inputStream = context.contentResolver.openInputStream(uri)
            val file = File(context.cacheDir, "upload_chat.txt")

            try {
                inputStream?.use { input ->
                    file.outputStream().use { output ->
                        input.copyTo(output)
                    }
                }

                // Build avatar file part (persona's own avatar, not user profile)
                var avatarFilePart: MultipartBody.Part? = null
                val avatarUri = state.selectedAvatarUri
                if (avatarUri != null) {
                    try {
                        val avatarStream = context.contentResolver.openInputStream(avatarUri)
                        val avatarFile = File(context.cacheDir, "persona_avatar_upload.jpg")
                        avatarStream?.use { input ->
                            avatarFile.outputStream().use { output -> input.copyTo(output) }
                        }
                        avatarStream?.close()
                        avatarFilePart = MultipartBody.Part.createFormData(
                            "avatar_file",
                            avatarFile.name,
                            avatarFile.asRequestBody("image/*".toMediaTypeOrNull())
                        )
                        // Don't delete yet — need the file until request completes
                    } catch (_: Exception) {
                        // Continue without avatar
                    }
                }

                val filePart = MultipartBody.Part.createFormData(
                    "file",
                    file.name,
                    file.asRequestBody("text/plain".toMediaTypeOrNull())
                )
                val nameBody = state.personaName.ifBlank { "未命名角色" }
                    .toRequestBody("text/plain".toMediaTypeOrNull())
                val consentBody = state.consentAgreed.toString()
                    .toRequestBody("text/plain".toMediaTypeOrNull())

                Log.d(logTag, "create persona upload request hasConsent=${state.consentAgreed}")
                personaRepository.uploadPersona(nameBody, filePart, null, consentBody, avatarFilePart).fold(
                    onSuccess = { persona ->
                        Log.d(logTag, "create persona upload success personaId=${persona.id}")
                        // Clean up avatar temp file
                        avatarFilePart?.let {
                            try { File(context.cacheDir, "persona_avatar_upload.jpg").delete() } catch (_: Exception) {}
                        }
                        _uiState.value = _uiState.value.copy(
                            isUploading = false,
                            uploadSuccess = true,
                            createdPersonaId = persona.id,
                            selectedFileName = null,
                            selectedUri = null,
                            selectedAvatarUri = null,
                            personaName = ""
                        )
                    },
                    onFailure = { e ->
                        Log.d(logTag, "create persona upload failed message=${e.message}")
                        _uiState.value = _uiState.value.copy(
                            isUploading = false,
                            uploadError = e.message ?: "上传失败"
                        )
                    }
                )
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isUploading = false,
                    uploadError = "文件处理错误: ${e.message}"
                )
            } finally {
                file.delete()
            }
        }
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(uploadError = null)
    }
}

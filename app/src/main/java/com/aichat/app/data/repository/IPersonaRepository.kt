package com.aichat.app.data.repository

import com.aichat.app.data.model.Persona
import com.aichat.app.data.model.PresetPersona
import com.aichat.app.data.model.UploadPersonaResponse
import okhttp3.MultipartBody
import okhttp3.RequestBody

interface IPersonaRepository {
    suspend fun getPersonas(): Result<List<Persona>>
    suspend fun getPersona(personaId: Int): Result<Persona>
    suspend fun deletePersona(personaId: Int): Result<Unit>
    suspend fun uploadPersona(
        name: RequestBody,
        filePart: MultipartBody.Part,
        avatar: RequestBody?,
        consentAgreed: RequestBody? = null,
        avatarFilePart: MultipartBody.Part? = null
    ): Result<UploadPersonaResponse>
    suspend fun getPresetPersonas(): Result<List<PresetPersona>>
    suspend fun createFromPreset(
        presetId: String,
        name: RequestBody? = null,
        gender: RequestBody? = null,
        personality: RequestBody? = null,
        avatarFilePart: MultipartBody.Part? = null
    ): Result<UploadPersonaResponse>
    suspend fun updatePersona(
        personaId: Int,
        name: RequestBody? = null,
        avatarFilePart: MultipartBody.Part? = null
    ): Result<Persona>
}

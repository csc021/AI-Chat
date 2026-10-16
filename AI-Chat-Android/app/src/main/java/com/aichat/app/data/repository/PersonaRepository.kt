package com.aichat.app.data.repository

import com.aichat.app.data.model.Persona
import com.aichat.app.data.model.PresetPersona
import com.aichat.app.data.model.UploadPersonaResponse
import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.Response

class PersonaRepository : BaseRepository(), IPersonaRepository {
    override suspend fun getPersonas(): Result<List<Persona>> {
        return apiCall { api.getPersonas() }
    }

    override suspend fun getPersona(personaId: Int): Result<Persona> {
        return apiCall { api.getPersona(personaId) }
    }

    override suspend fun deletePersona(personaId: Int): Result<Unit> {
        return apiCall {
            val response = api.deletePersona(personaId)
            if (response.isSuccessful) Response.success(Unit)
            else Response.error(response.code(), response.errorBody()!!)
        }
    }

    override suspend fun uploadPersona(
        name: RequestBody,
        filePart: MultipartBody.Part,
        avatar: RequestBody?,
        consentAgreed: RequestBody?,
        avatarFilePart: MultipartBody.Part?
    ): Result<UploadPersonaResponse> {
        return apiCall {
            api.uploadPersona(
                name = name,
                file = filePart,
                avatar = avatar,
                consentAgreed = consentAgreed,
                avatar_file = avatarFilePart
            )
        }
    }

    override suspend fun getPresetPersonas(): Result<List<PresetPersona>> {
        return apiCall { api.getPresetPersonas() }
    }

    override suspend fun createFromPreset(
        presetId: String,
        name: RequestBody?,
        gender: RequestBody?,
        personality: RequestBody?,
        avatarFilePart: MultipartBody.Part?
    ): Result<UploadPersonaResponse> {
        return apiCall {
            api.createFromPreset(
                presetId = presetId,
                name = name,
                gender = gender,
                personality = personality,
                avatar_file = avatarFilePart
            )
        }
    }

    override suspend fun updatePersona(
        personaId: Int,
        name: RequestBody?,
        avatarFilePart: MultipartBody.Part?
    ): Result<Persona> {
        return apiCall {
            api.updatePersona(
                personaId = personaId,
                name = name,
                avatar_file = avatarFilePart
            )
        }
    }
}

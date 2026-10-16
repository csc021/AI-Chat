package com.aichat.app.domain.chat.usecase

import com.aichat.app.data.chat.repository.IChatRepository
import javax.inject.Inject
import okhttp3.MultipartBody

class ChatMediaUseCase @Inject constructor(
    private val repository: IChatRepository,
) {
    suspend fun uploadImage(file: MultipartBody.Part) = repository.uploadChatImage(file)
    suspend fun uploadAudio(file: MultipartBody.Part) = repository.uploadChatAudio(file)
    suspend fun uploadVideo(file: MultipartBody.Part) = repository.uploadChatVideo(file)
}

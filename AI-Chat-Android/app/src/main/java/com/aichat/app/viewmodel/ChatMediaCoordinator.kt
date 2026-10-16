package com.aichat.app.viewmodel

import android.app.Application
import android.net.Uri
import com.aichat.app.domain.chat.usecase.ChatMediaUseCase
import java.io.File
import javax.inject.Inject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody

/** Handles media validation, cache materialization, upload and cleanup. */
class ChatMediaCoordinator @Inject constructor(
    private val application: Application,
    private val mediaUseCase: ChatMediaUseCase,
) {
    suspend fun uploadImage(uri: Uri): Result<String> = withContext(Dispatchers.IO) {
        val upload = supportedImageUpload(application.contentResolver.getType(uri))
            ?: return@withContext failure("仅支持 JPEG、PNG 或 WebP 图片")
        uploadUri(uri, "chat_image_${System.currentTimeMillis()}${upload.extension}", upload.mimeType) {
            mediaUseCase.uploadImage(it)
        }
    }

    suspend fun uploadVideo(uri: Uri): Result<String> = withContext(Dispatchers.IO) {
        val upload = supportedVideoUpload(application.contentResolver.getType(uri))
            ?: return@withContext failure("仅支持 MP4、MOV、WebM 或 MKV 视频")
        uploadUri(uri, "chat_video_${System.currentTimeMillis()}${upload.extension}", upload.mimeType) {
            mediaUseCase.uploadVideo(it)
        }
    }

    suspend fun uploadVoice(filePath: String): Result<String> = withContext(Dispatchers.IO) {
        val file = File(filePath)
        if (!file.exists() || file.length() <= 0L) {
            file.delete()
            return@withContext failure("语音录制失败，请重试")
        }
        uploadFile(file, "audio/mp4") { mediaUseCase.uploadAudio(it) }
    }

    private suspend fun uploadUri(
        uri: Uri,
        fileName: String,
        mimeType: String,
        upload: suspend (MultipartBody.Part) -> Result<com.aichat.app.data.model.ImageUploadResponse>,
    ): Result<String> {
        val file = File(application.cacheDir, fileName)
        return try {
            application.contentResolver.openInputStream(uri)?.use { input ->
                file.outputStream().use { output -> input.copyTo(output) }
            } ?: return failure("媒体读取失败")
            uploadFile(file, mimeType, upload)
        } catch (_: Exception) {
            failure("媒体读取失败")
        }
    }

    private suspend fun uploadFile(
        file: File,
        mimeType: String,
        upload: suspend (MultipartBody.Part) -> Result<com.aichat.app.data.model.ImageUploadResponse>,
    ): Result<String> {
        return try {
            val part = MultipartBody.Part.createFormData(
                "file",
                file.name,
                file.asRequestBody(mimeType.toMediaTypeOrNull())
            )
            upload(part).map { it.url }
        } finally {
            file.delete()
        }
    }

    private fun failure(message: String): Result<String> = Result.failure(IllegalStateException(message))
}

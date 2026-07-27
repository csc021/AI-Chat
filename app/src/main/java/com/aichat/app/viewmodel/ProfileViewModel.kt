package com.aichat.app.viewmodel

import android.app.Application
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import com.aichat.app.data.model.UpdateCheckResponse
import com.aichat.app.data.repository.TokenManager
import com.aichat.app.data.repository.UpdateRepository
import com.aichat.app.data.repository.UserRepository
import com.aichat.app.core.security.ApiKeyStore
import com.aichat.app.update.UpdateManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import com.aichat.app.BuildConfig
import javax.inject.Inject

data class ProfileUiState(
    val nickname: String = "",
    val phone: String = "",
    val email: String = "",
    val avatar: String = "",
    val conversationCount: Int = 0,
    val usageDays: Int = 0,
    val favoriteCount: Int = 0,
    val isLoading: Boolean = false,
    val uploadingAvatar: Boolean = false,
    val message: String? = null,
    val error: String? = null,
    // Edit dialog
    val showEditDialog: Boolean = false,
    val editField: String = "",
    val editValue: String = "",
    // Password dialog
    val showPasswordDialog: Boolean = false,
    val oldPassword: String = "",
    val newPassword: String = "",
    val confirmNewPassword: String = "",
    // Theme dialog
    val showThemeDialog: Boolean = false,
    val themeMode: String = "system",
    val pendingThemeMode: String = "system",
    // API settings dialog
    val showApiDialog: Boolean = false,
    val apiKey: String = "",
    // Favorites
    val showFavoritesDialog: Boolean = false,
    val favoriteMessages: List<FavoriteMessage> = emptyList(),
    // Notifications
    val showNotificationsDialog: Boolean = false,
    val notificationsEnabled: Boolean = true,
    val replyNotifications: Boolean = true,
    val productNotifications: Boolean = false,
    // Privacy / help
    val showPrivacyDialog: Boolean = false,
    val showHelpDialog: Boolean = false,
    val feedbackContact: String = "",
    val feedbackContent: String = "",
    val accountDeleted: Boolean = false,
    // Update
    val showUpdateDialog: Boolean = false,
    val updateInfo: UpdateCheckResponse? = null,
    val downloadProgress: Int = -1,
    val isDownloading: Boolean = false,
    val downloadedApkPath: String = ""
)

data class FavoriteMessage(
    val key: String,
    val role: String,
    val content: String
)

@HiltViewModel
class ProfileViewModel @Inject constructor(
    application: Application,
    private val userRepository: UserRepository,
    private val updateRepository: UpdateRepository,
    private val tokenManager: TokenManager,
    private val apiKeyStore: ApiKeyStore,
) : AndroidViewModel(application) {

    private val prefs = application.getSharedPreferences("chat_prefs", 0)

    private val _uiState = MutableStateFlow(ProfileUiState())
    val uiState: StateFlow<ProfileUiState> = _uiState.asStateFlow()

    init {
        loadCachedProfile()
        loadProfile()
        loadPreferences()
    }

    private fun loadCachedProfile() {
        viewModelScope.launch {
            val cachedNickname = tokenManager.getCachedNickname()
            val cachedAvatar = tokenManager.getCachedAvatar()
            val cachedPhone = tokenManager.getCachedPhone()
            val cachedEmail = tokenManager.getCachedEmail()
            if (cachedNickname.isNotBlank() || cachedAvatar.isNotBlank()) {
                _uiState.value = _uiState.value.copy(
                    nickname = cachedNickname,
                    avatar = cachedAvatar,
                    phone = cachedPhone,
                    email = cachedEmail
                )
            }
        }
    }

    fun loadProfile() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            userRepository.getProfile().fold(
                onSuccess = { user ->
                    tokenManager.saveUser(user)
                    _uiState.value = _uiState.value.copy(
                        nickname = user.nickname,
                        phone = user.phone ?: "",
                        email = user.email ?: "",
                        avatar = user.avatar ?: "",
                        conversationCount = user.totalConversations ?: 0,
                        usageDays = user.daysUsed ?: 1,
                        isLoading = false
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = e.message
                    )
                }
            )
        }
    }

    private fun loadPreferences() {
        _uiState.value = _uiState.value.copy(
            themeMode = prefs.getString("theme_mode", "system") ?: "system",
            pendingThemeMode = prefs.getString("theme_mode", "system") ?: "system",
            apiKey = apiKeyStore.getApiKey(),
            favoriteMessages = loadFavoriteMessages(),
            favoriteCount = loadFavoriteMessages().size,
            notificationsEnabled = prefs.getBoolean("notifications_enabled", true),
            replyNotifications = prefs.getBoolean("reply_notifications", true),
            productNotifications = prefs.getBoolean("product_notifications", false)
        )
    }

    fun onAvatarSelected(uri: Uri) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(uploadingAvatar = true)
            val context = getApplication<Application>()
            try {
                val inputStream = context.contentResolver.openInputStream(uri)
                val file = File(context.cacheDir, "avatar_upload.jpg")
                inputStream?.use { input ->
                    file.outputStream().use { output -> input.copyTo(output) }
                }
                inputStream?.close()

                val filePart = MultipartBody.Part.createFormData(
                    "file", file.name,
                    file.asRequestBody("image/*".toMediaTypeOrNull())
                )
                userRepository.uploadAvatar(filePart).fold(
                    onSuccess = { user ->
                        tokenManager.saveUser(user)
                        _uiState.value = _uiState.value.copy(
                            avatar = user.avatar ?: "",
                            uploadingAvatar = false,
                            message = "头像更新成功"
                        )
                    },
                    onFailure = { e ->
                        _uiState.value = _uiState.value.copy(
                            uploadingAvatar = false,
                            error = e.message
                        )
                    }
                )
                file.delete()
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    uploadingAvatar = false,
                    error = "头像处理失败: ${e.message}"
                )
            }
        }
    }

    // ═══════ Edit Functions ═══════

    fun onEditClick(field: String) {
        val current = when (field) {
            "nickname" -> _uiState.value.nickname
            "phone" -> _uiState.value.phone
            "email" -> _uiState.value.email
            else -> ""
        }
        _uiState.value = _uiState.value.copy(
            showEditDialog = true, editField = field, editValue = current,
            message = null, error = null
        )
    }

    fun onEditValueChange(value: String) {
        _uiState.value = _uiState.value.copy(editValue = value)
    }

    fun onEditSave() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true)
            userRepository.updateProfile(
                nickname = if (state.editField == "nickname") state.editValue else null,
                avatar = null,
                email = if (state.editField == "email") state.editValue else null
            ).fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(
                        showEditDialog = false, isLoading = false, message = "修改成功"
                    )
                    loadProfile()
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false, error = e.message
                    )
                }
            )
        }
    }

    fun onEditDismiss() {
        _uiState.value = _uiState.value.copy(showEditDialog = false)
    }

    // ═══════ Password Functions ═══════

    fun onChangePasswordClick() {
        _uiState.value = _uiState.value.copy(
            showPasswordDialog = true, oldPassword = "", newPassword = "",
            confirmNewPassword = "", message = null, error = null
        )
    }

    fun onOldPasswordChange(v: String) { _uiState.value = _uiState.value.copy(oldPassword = v) }
    fun onNewPasswordChange(v: String) { _uiState.value = _uiState.value.copy(newPassword = v) }
    fun onConfirmNewPasswordChange(v: String) { _uiState.value = _uiState.value.copy(confirmNewPassword = v) }

    fun onChangePasswordSave() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true)
            userRepository.changePassword(state.oldPassword, state.newPassword).fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(
                        showPasswordDialog = false, isLoading = false, message = "密码修改成功"
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false, error = e.message
                    )
                }
            )
        }
    }

    fun onPasswordDialogDismiss() {
        _uiState.value = _uiState.value.copy(showPasswordDialog = false)
    }

    // ═══════ Theme Functions ═══════

    fun onThemeClick() {
        _uiState.value = _uiState.value.copy(
            showThemeDialog = true,
            pendingThemeMode = _uiState.value.themeMode
        )
    }

    fun onThemeModeChange(mode: String) {
        _uiState.value = _uiState.value.copy(pendingThemeMode = mode)
    }

    fun onThemeConfirm(): String {
        val mode = _uiState.value.pendingThemeMode
        prefs.edit().putString("theme_mode", mode).apply()
        _uiState.value = _uiState.value.copy(themeMode = mode, showThemeDialog = false)
        return mode
    }

    fun onThemeDismiss() {
        _uiState.value = _uiState.value.copy(
            showThemeDialog = false,
            pendingThemeMode = _uiState.value.themeMode
        )
    }

    fun getThemeMode(): String {
        return prefs.getString("theme_mode", "system") ?: "system"
    }

    // ═══════ API Settings Functions ═══════

    fun onApiSettingsClick() {
        _uiState.value = _uiState.value.copy(showApiDialog = true)
    }

    fun onApiKeyChange(key: String) {
        _uiState.value = _uiState.value.copy(apiKey = key)
    }

    fun onApiSave() {
        val key = _uiState.value.apiKey
        apiKeyStore.saveApiKey(key)
        _uiState.value = _uiState.value.copy(
            showApiDialog = false, message = "API Key 已保存"
        )
    }

    fun onApiDismiss() {
        _uiState.value = _uiState.value.copy(showApiDialog = false)
    }

    fun getApiKey(): String {
        return apiKeyStore.getApiKey()
    }

    // ═══════ Background Preferences (shared with ChatViewModel) ═══════

    fun getBackgroundColor(): Int = prefs.getInt("bg_color", -1)
    fun getBackgroundImageUri(): String = prefs.getString("bg_image_uri", "") ?: ""

    // ═══════ Favorites ═══════

    fun onFavoritesClick() {
        val favorites = loadFavoriteMessages()
        _uiState.value = _uiState.value.copy(
            showFavoritesDialog = true,
            favoriteMessages = favorites,
            favoriteCount = favorites.size
        )
    }

    fun onFavoritesDismiss() {
        _uiState.value = _uiState.value.copy(showFavoritesDialog = false)
    }

    private fun loadFavoriteMessages(): List<FavoriteMessage> {
        return prefs.getStringSet("favorite_messages", emptySet())
            ?.mapNotNull { raw ->
                val parts = raw.split("\t", limit = 3)
                if (parts.size == 3) {
                    FavoriteMessage(parts[0], parts[1], parts[2].replace("\\n", "\n"))
                } else {
                    null
                }
            }
            ?.sortedBy { it.content }
            ?: emptyList()
    }

    // ═══════ Notifications ═══════

    fun onNotificationsClick() {
        _uiState.value = _uiState.value.copy(showNotificationsDialog = true)
    }

    fun onNotificationsDismiss() {
        _uiState.value = _uiState.value.copy(showNotificationsDialog = false)
    }

    fun onNotificationsEnabledChange(enabled: Boolean) {
        prefs.edit().putBoolean("notifications_enabled", enabled).apply()
        _uiState.value = _uiState.value.copy(notificationsEnabled = enabled)
    }

    fun onReplyNotificationsChange(enabled: Boolean) {
        prefs.edit().putBoolean("reply_notifications", enabled).apply()
        _uiState.value = _uiState.value.copy(replyNotifications = enabled)
    }

    fun onProductNotificationsChange(enabled: Boolean) {
        prefs.edit().putBoolean("product_notifications", enabled).apply()
        _uiState.value = _uiState.value.copy(productNotifications = enabled)
    }

    // ═══════ Privacy ═══════

    fun onPrivacyClick() {
        _uiState.value = _uiState.value.copy(showPrivacyDialog = true)
    }

    fun onPrivacyDismiss() {
        _uiState.value = _uiState.value.copy(showPrivacyDialog = false)
    }

    fun deleteAllChats() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            userRepository.deleteAllChats().fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        showPrivacyDialog = false,
                        conversationCount = 0,
                        message = "聊天记录已删除"
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    fun deleteAccount() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null)
            userRepository.deleteAccount().fold(
                onSuccess = {
                    prefs.edit().clear().apply()
                    apiKeyStore.clear()
                    tokenManager.clear()
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        showPrivacyDialog = false,
                        accountDeleted = true
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    // ═══════ Help / Feedback ═══════

    fun onHelpClick() {
        _uiState.value = _uiState.value.copy(showHelpDialog = true)
    }

    fun onHelpDismiss() {
        _uiState.value = _uiState.value.copy(showHelpDialog = false)
    }

    fun onFeedbackContactChange(value: String) {
        _uiState.value = _uiState.value.copy(feedbackContact = value)
    }

    fun onFeedbackContentChange(value: String) {
        _uiState.value = _uiState.value.copy(feedbackContent = value)
    }

    fun submitFeedback() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true, error = null)
            userRepository.submitFeedback(
                contact = state.feedbackContact.ifBlank { null },
                content = state.feedbackContent
            ).fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        showHelpDialog = false,
                        feedbackContent = "",
                        message = it.message
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    // ═══════ Update ═══════

    fun checkUpdate() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, error = null, message = null)
            updateRepository.checkUpdate(BuildConfig.VERSION_NAME).fold(
                onSuccess = { update ->
                    if (update.hasUpdate) {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            showUpdateDialog = true,
                            updateInfo = update
                        )
                    } else {
                        _uiState.value = _uiState.value.copy(
                            isLoading = false,
                            message = "当前已是最新版本"
                        )
                    }
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    fun downloadUpdate() {
        val update = _uiState.value.updateInfo ?: return
        val url = update.downloadUrl ?: return
        val context = getApplication<Application>()
        val updateManager = UpdateManager(context)

        _uiState.value = _uiState.value.copy(isDownloading = true, downloadProgress = 0)

        viewModelScope.launch {
            updateManager.downloadApkDirect(
                url = url,
                onProgress = { progress ->
                    _uiState.value = _uiState.value.copy(downloadProgress = progress)
                },
                onComplete = { file ->
                    if (!updateManager.verifySha256(file, update.sha256)) {
                        _uiState.value = _uiState.value.copy(
                            isDownloading = false,
                            error = "安装包校验失败，请重新下载"
                        )
                        return@downloadApkDirect
                    }
                    _uiState.value = _uiState.value.copy(
                        isDownloading = false,
                        downloadProgress = 100,
                        downloadedApkPath = file.absolutePath
                    )
                    updateManager.installApk(file)
                },
                onError = { error ->
                    _uiState.value = _uiState.value.copy(
                        isDownloading = false,
                        error = error
                    )
                }
            )
        }
    }

    fun installDownloadedApk() {
        val path = _uiState.value.downloadedApkPath
        if (path.isNotBlank()) {
            UpdateManager(getApplication()).installApk(File(path))
        }
    }

    fun dismissUpdate() {
        _uiState.value = _uiState.value.copy(
            showUpdateDialog = false,
            updateInfo = null,
            downloadProgress = -1,
            isDownloading = false
        )
    }

    fun clearMessage() {
        _uiState.value = _uiState.value.copy(message = null, error = null)
    }
}

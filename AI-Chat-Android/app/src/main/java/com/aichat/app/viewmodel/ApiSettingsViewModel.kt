package com.aichat.app.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import com.aichat.app.data.chat.local.ChatApiConfig
import com.aichat.app.data.chat.local.ChatPreferenceStore
import com.aichat.app.data.model.ApiConfigRequest
import com.aichat.app.data.model.PingRequest
import com.aichat.app.data.model.ProviderStatus
import com.aichat.app.data.repository.SystemRepository
import com.aichat.app.domain.chat.ChatRequestActivity
import java.security.MessageDigest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import javax.inject.Inject

data class ApiSettingsConfig(
    val provider: String = "zhipu",
    val customEndpoint: String = "",
    val customApiKey: String = "",
    val customModel: String = ""
)

enum class ApiValidationState { UNVALIDATED, VALIDATING, VALID, INVALID }

data class ApiSettingsUiState(
    val activeConfig: ApiSettingsConfig = ApiSettingsConfig(),
    val draftConfig: ApiSettingsConfig = activeConfig,
    val validationState: ApiValidationState = ApiValidationState.UNVALIDATED,
    val validatedFingerprint: String? = null,
    val providers: List<ProviderStatus> = emptyList(),
    val showApiKey: Boolean = false,
    val isRefreshing: Boolean = false,
    val isTesting: Boolean = false,
    val isSaving: Boolean = false,
    val chatBusy: Boolean = false,
    val message: String? = null,
    val error: String? = null
) {
    val selectedProvider: String get() = draftConfig.provider
    val customEndpoint: String get() = draftConfig.customEndpoint
    val customApiKey: String get() = draftConfig.customApiKey
    val customModel: String get() = draftConfig.customModel
    val currentProvider: String get() = activeConfig.provider
    val currentProviderName: String get() = providerLabel(activeConfig.provider)
    val currentModelName: String get() = modelNameFor(activeConfig, providers)
    val isLoading: Boolean get() = isRefreshing || isTesting || isSaving
    val canSave: Boolean
        get() = !chatBusy && !isSaving && !isTesting &&
            validationState == ApiValidationState.VALID &&
            validatedFingerprint == fingerprint(draftConfig)
}

@HiltViewModel
class ApiSettingsViewModel @Inject constructor(
    application: Application,
    private val systemRepository: SystemRepository,
    private val preferenceStore: ChatPreferenceStore,
) : AndroidViewModel(application) {
    private val initialConfig = preferenceStore.savedApiSettings().toSettingsConfig()
    private val _uiState = MutableStateFlow(
        ApiSettingsUiState(activeConfig = initialConfig, draftConfig = initialConfig)
    )
    val uiState: StateFlow<ApiSettingsUiState> = _uiState.asStateFlow()

    init {
        refreshStatus()
        viewModelScope.launch {
            ChatRequestActivity.isBusy.collectLatest { busy ->
                _uiState.value = _uiState.value.copy(chatBusy = busy)
            }
        }
    }

    fun refreshStatus() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isRefreshing = true, error = null)
            systemRepository.getApiStatus().fold(
                onSuccess = { status ->
                    _uiState.value = _uiState.value.copy(
                        isRefreshing = false,
                        providers = status.providers
                    )
                },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(
                        isRefreshing = false,
                        error = error.message ?: "API 状态读取失败"
                    )
                }
            )
        }
    }

    fun selectProvider(value: String) = updateDraft { copy(provider = value) }
    fun onEndpointChange(value: String) = updateDraft { copy(customEndpoint = value) }
    fun onApiKeyChange(value: String) = updateDraft { copy(customApiKey = value) }
    fun onModelChange(value: String) = updateDraft { copy(customModel = value) }

    private fun updateDraft(transform: ApiSettingsConfig.() -> ApiSettingsConfig) {
        val state = _uiState.value
        val next = state.draftConfig.transform()
        _uiState.value = invalidateValidation(state, next)
    }

    fun toggleApiKeyVisible() {
        _uiState.value = _uiState.value.copy(showApiKey = !_uiState.value.showApiKey)
    }

    fun pingSelected() {
        val draft = _uiState.value.draftConfig
        validateDraft(draft)?.let { message ->
            _uiState.value = _uiState.value.copy(
                validationState = ApiValidationState.INVALID,
                validatedFingerprint = null,
                error = message,
                message = null
            )
            return
        }
        val testedFingerprint = fingerprint(draft)
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isTesting = true,
                validationState = ApiValidationState.VALIDATING,
                error = null,
                message = null
            )
            systemRepository.pingProvider(draft.toPingRequest()).fold(
                onSuccess = { ping ->
                    if (fingerprint(_uiState.value.draftConfig) != testedFingerprint) return@fold
                    val valid = ping.status == "ok"
                    _uiState.value = applyValidationResult(
                        state = _uiState.value,
                        testedFingerprint = testedFingerprint,
                        valid = valid,
                        successMessage = "连接验证通过，延迟 ${ping.latencyMs}ms",
                        failureMessage = "连接验证失败：${statusLabel(ping.status)}"
                    )
                },
                onFailure = { error ->
                    if (fingerprint(_uiState.value.draftConfig) != testedFingerprint) return@fold
                    _uiState.value = _uiState.value.copy(
                        isTesting = false,
                        validationState = ApiValidationState.INVALID,
                        validatedFingerprint = null,
                        error = error.message ?: "连接验证失败"
                    )
                }
            )
            if (fingerprint(_uiState.value.draftConfig) != testedFingerprint && _uiState.value.isTesting) {
                _uiState.value = _uiState.value.copy(isTesting = false)
            }
        }
    }

    fun save() {
        val state = _uiState.value
        val draft = state.draftConfig
        val currentFingerprint = fingerprint(draft)
        if (state.chatBusy) {
            _uiState.value = state.copy(error = "当前回复完成后才能切换 API")
            return
        }
        if (state.validationState != ApiValidationState.VALID || state.validatedFingerprint != currentFingerprint) {
            _uiState.value = state.copy(error = "请先测试并通过当前草稿配置")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isSaving = true, error = null, message = null)
            systemRepository.saveApiConfig(draft.toApiConfigRequest()).fold(
                onSuccess = {
                    if (fingerprint(_uiState.value.draftConfig) != currentFingerprint) {
                        _uiState.value = _uiState.value.copy(isSaving = false)
                        return@fold
                    }
                    if (_uiState.value.chatBusy) {
                        _uiState.value = _uiState.value.copy(
                            isSaving = false,
                            error = "聊天请求已开始，请在当前回复完成后再次保存"
                        )
                        return@fold
                    }
                    if (!preferenceStore.saveApiConfig(draft.toChatApiConfig())) {
                        _uiState.value = _uiState.value.copy(isSaving = false, error = "本地安全存储失败，原配置仍然生效")
                        return@fold
                    }
                    _uiState.value = commitValidatedDraft(_uiState.value).copy(
                        isSaving = false,
                        message = "API 设置已保存，将从下一条消息生效"
                    )
                },
                onFailure = { error ->
                    _uiState.value = _uiState.value.copy(
                        isSaving = false,
                        error = error.message ?: "保存失败，原配置仍然生效"
                    )
                }
            )
        }
    }
}

internal fun validateDraft(config: ApiSettingsConfig): String? {
    if (config.provider.isBlank()) return "请选择 API 供应商"
    if (config.provider != "custom") return null
    if (config.customEndpoint.isBlank()) return "请输入自定义 API 端点"
    val endpoint = config.customEndpoint.toHttpUrlOrNull()
    if (endpoint == null || (endpoint.scheme != "http" && endpoint.scheme != "https")) {
        return "API 端点必须是有效的 HTTP(S) 地址"
    }
    if (config.customApiKey.isBlank()) return "请输入自定义 API 密钥"
    if (config.customModel.isBlank()) return "请输入自定义模型名称"
    return null
}

internal fun invalidateValidation(
    state: ApiSettingsUiState,
    draft: ApiSettingsConfig
): ApiSettingsUiState = state.copy(
    draftConfig = draft,
    validationState = ApiValidationState.UNVALIDATED,
    validatedFingerprint = null,
    message = null,
    error = null
)

internal fun applyValidationResult(
    state: ApiSettingsUiState,
    testedFingerprint: String,
    valid: Boolean,
    successMessage: String,
    failureMessage: String
): ApiSettingsUiState {
    if (fingerprint(state.draftConfig) != testedFingerprint) {
        return state.copy(isTesting = false)
    }
    return state.copy(
        isTesting = false,
        validationState = if (valid) ApiValidationState.VALID else ApiValidationState.INVALID,
        validatedFingerprint = testedFingerprint.takeIf { valid },
        message = successMessage.takeIf { valid },
        error = failureMessage.takeUnless { valid }
    )
}

internal fun commitValidatedDraft(state: ApiSettingsUiState): ApiSettingsUiState {
    val validated = state.validationState == ApiValidationState.VALID &&
        state.validatedFingerprint == fingerprint(state.draftConfig)
    if (state.chatBusy || !validated) return state
    return state.copy(activeConfig = state.draftConfig, error = null)
}

internal fun fingerprint(config: ApiSettingsConfig): String {
    val value = listOf(
        config.provider,
        config.customEndpoint.trim(),
        config.customApiKey,
        config.customModel.trim()
    ).joinToString("\u0000")
    return MessageDigest.getInstance("SHA-256")
        .digest(value.toByteArray(Charsets.UTF_8))
        .joinToString("") { "%02x".format(it) }
}

private fun ChatApiConfig.toSettingsConfig() = ApiSettingsConfig(
    provider = provider ?: "zhipu",
    customEndpoint = apiEndpoint.orEmpty(),
    customApiKey = apiKey.orEmpty(),
    customModel = model.orEmpty()
)

private fun ApiSettingsConfig.toChatApiConfig() = ChatApiConfig(
    provider = provider,
    apiKey = customApiKey,
    apiEndpoint = customEndpoint,
    model = customModel
)

private fun ApiSettingsConfig.toPingRequest() = PingRequest(
    provider = provider,
    endpoint = customEndpoint.takeIf { provider == "custom" },
    apiKey = customApiKey.takeIf { provider == "custom" },
    model = customModel.takeIf { provider == "custom" }
)

private fun ApiSettingsConfig.toApiConfigRequest() = ApiConfigRequest(
    provider = provider,
    endpoint = customEndpoint.takeIf { provider == "custom" && it.isNotBlank() },
    apiKey = customApiKey.takeIf { provider == "custom" && it.isNotBlank() },
    model = customModel.takeIf { provider == "custom" && it.isNotBlank() }
)

private fun providerLabel(provider: String): String = when (provider) {
    "zhipu" -> "智谱 GLM"
    "zhipu_multimodal" -> "智谱多模态 GLM-4.6V"
    "deepseek" -> "DeepSeek"
    "openai" -> "GPT-5.5"
    "custom" -> "自定义 API"
    else -> provider
}

private fun modelNameFor(config: ApiSettingsConfig, providers: List<ProviderStatus>): String {
    return if (config.provider == "custom") {
        config.customModel.ifBlank { "未配置模型" }
    } else {
        providers.firstOrNull { it.name == config.provider }?.model.orEmpty().ifBlank { "未配置模型" }
    }
}

private fun statusLabel(status: String): String = when (status) {
    "ok" -> "可用"
    "not_configured" -> "未配置"
    "unknown_provider" -> "未知供应商"
    "request_failed" -> "连接失败"
    else -> status
}

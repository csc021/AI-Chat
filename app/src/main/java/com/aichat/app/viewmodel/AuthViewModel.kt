package com.aichat.app.viewmodel

import android.app.Application
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import com.aichat.app.data.api.RetrofitClient
import com.aichat.app.data.repository.AuthRepository
import com.aichat.app.data.repository.TokenManager
import com.aichat.app.data.repository.UserRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class AuthUiState(
    val isLoggedIn: Boolean = false,
    val account: String = "",        // phone or email for login
    val password: String = "",
    val nickname: String = "",       // for register
    val confirmPassword: String = "",
    val termsAgreed: Boolean = false,
    val loginTermsAgreed: Boolean = false,  // separate terms for login page
    val isLoading: Boolean = false,
    val error: String? = null,
    // Forgot password
    val forgotPasswordStep: Int = 0,  // 0=input account, 1=input code+password
    val resetCode: String = "",
    val resetNewPassword: String = "",
    val resetConfirmPassword: String = "",
    val resetMessage: String? = null
)

@HiltViewModel
class AuthViewModel @Inject constructor(
    application: Application,
    private val authRepository: AuthRepository,
    private val userRepository: UserRepository,
    private val tokenManager: TokenManager,
) : AndroidViewModel(application) {
    private val logTag = "SessionChain"

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            tokenManager.restoreToken()
            val token = tokenManager.getToken()
            if (token != null) {
                _uiState.value = _uiState.value.copy(isLoggedIn = true)
                userRepository.getProfile().fold(
                    onSuccess = { user -> tokenManager.saveUser(user) },
                    onFailure = { /* profile refresh is best-effort on startup */ }
                )
            }
        }
        // Register session expired callback — auto logout on 401
        RetrofitClient.onSessionExpired = {
            viewModelScope.launch {
                tokenManager.clear()
                _uiState.value = AuthUiState()
            }
        }
    }

    fun onAccountChange(account: String) {
        _uiState.value = _uiState.value.copy(account = account, error = null)
    }

    fun onPasswordChange(password: String) {
        _uiState.value = _uiState.value.copy(password = password, error = null)
    }

    fun onNicknameChange(nickname: String) {
        _uiState.value = _uiState.value.copy(nickname = nickname, error = null)
    }

    fun onConfirmPasswordChange(password: String) {
        _uiState.value = _uiState.value.copy(confirmPassword = password, error = null)
    }

    fun login() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true, error = null)
            val result = authRepository.login(state.account, state.password)
            result.fold(
                onSuccess = { auth ->
                    tokenManager.saveSession(auth.accessToken, auth.refreshToken, auth.user)
                    Log.d(logTag, "login success session saved userId=${auth.user.id} hasAccess=${auth.accessToken.isNotBlank()} hasRefresh=${!auth.refreshToken.isNullOrBlank()}")
                    _uiState.value = _uiState.value.copy(
                        isLoggedIn = true,
                        isLoading = false,
                        password = "",
                        confirmPassword = ""
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = e.message ?: "登录失败"
                    )
                }
            )
        }
    }

    fun register() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true, error = null)

            // Use account as phone if it looks like a phone number, otherwise email
            val isPhone = state.account.all { it.isDigit() }
            val result = authRepository.register(
                phone = if (isPhone) state.account else null,
                email = if (!isPhone) state.account else null,
                password = state.password,
                nickname = state.nickname.ifBlank { "用户${(1000..9999).random()}" }
            )
            result.fold(
                onSuccess = { auth ->
                    tokenManager.saveSession(auth.accessToken, auth.refreshToken, auth.user)
                    Log.d(logTag, "register success session saved userId=${auth.user.id} hasAccess=${auth.accessToken.isNotBlank()} hasRefresh=${!auth.refreshToken.isNullOrBlank()}")
                    _uiState.value = _uiState.value.copy(
                        isLoggedIn = true,
                        isLoading = false,
                        password = "",
                        confirmPassword = ""
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        error = e.message ?: "注册失败"
                    )
                }
            )
        }
    }

    fun logout() {
        viewModelScope.launch {
            tokenManager.clear()
            _uiState.value = AuthUiState()
        }
    }

    fun onTermsAgreedChange(agreed: Boolean) {
        _uiState.value = _uiState.value.copy(termsAgreed = agreed, error = null)
    }

    fun onLoginTermsAgreedChange(agreed: Boolean) {
        _uiState.value = _uiState.value.copy(loginTermsAgreed = agreed, error = null)
    }

    // ============ Forgot Password ============

    fun onResetCodeChange(v: String) {
        _uiState.value = _uiState.value.copy(resetCode = v)
    }
    fun onResetNewPasswordChange(v: String) {
        _uiState.value = _uiState.value.copy(resetNewPassword = v)
    }
    fun onResetConfirmPasswordChange(v: String) {
        _uiState.value = _uiState.value.copy(resetConfirmPassword = v)
    }

    fun sendResetCode() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true, error = null)
            authRepository.forgotPassword(state.account).fold(
                onSuccess = { resp ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        forgotPasswordStep = 1,
                        resetMessage = resp["message"] as? String ?: "验证码已发送"
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    fun verifyAndResetPassword() {
        val state = _uiState.value
        viewModelScope.launch {
            _uiState.value = state.copy(isLoading = true, error = null)
            authRepository.resetPassword(state.account, state.resetCode, state.resetNewPassword).fold(
                onSuccess = { resp ->
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        resetMessage = resp["message"] as? String ?: "密码重置成功",
                        // Go back to login
                        forgotPasswordStep = 0,
                        resetCode = "",
                        resetNewPassword = "",
                        resetConfirmPassword = ""
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(isLoading = false, error = e.message)
                }
            )
        }
    }

    fun exitForgotPassword() {
        _uiState.value = _uiState.value.copy(
            forgotPasswordStep = 0,
            resetCode = "",
            resetNewPassword = "",
            resetConfirmPassword = "",
            resetMessage = null,
            error = null
        )
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(error = null, resetMessage = null)
    }
}

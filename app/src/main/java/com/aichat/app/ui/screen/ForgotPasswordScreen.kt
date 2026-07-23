package com.aichat.app.ui.screen

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.ui.theme.*

enum class ResetStep { INPUT_ACCOUNT, INPUT_CODE }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ForgotPasswordScreen(
    account: String, code: String, newPassword: String, confirmPassword: String,
    currentStep: ResetStep, isLoading: Boolean, message: String?, error: String?,
    onAccountChange: (String) -> Unit, onCodeChange: (String) -> Unit,
    onNewPasswordChange: (String) -> Unit, onConfirmPasswordChange: (String) -> Unit,
    onSendCode: () -> Unit, onVerifyAndReset: () -> Unit, onGoBack: () -> Unit
) {
    val dark = appDarkTheme()
    val textColor = if (dark) DarkTextMain else TextMain
    val subColor = if (dark) DarkTextLight else Mist400
    var showNewPass by remember { mutableStateOf(false) }
    var showConfirmPass by remember { mutableStateOf(false) }

    AmbientBackground {
        Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(60.dp))
            Row(modifier = Modifier.fillMaxWidth()) {
                IconButton(onClick = onGoBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = textColor)
                }
            }

            Icon(Icons.Filled.LockReset, null, tint = MirrorPrimary, modifier = Modifier.size(48.dp))
            Spacer(Modifier.height(12.dp))
            Text("重置密码", fontSize = 20.sp, fontWeight = FontWeight.Medium, color = textColor)
            Spacer(Modifier.height(8.dp))
            Text("输入您的邮箱地址\n我们将发送验证码帮您重置", fontSize = 13.sp, color = subColor, textAlign = TextAlign.Center)
            Spacer(Modifier.height(32.dp))

            GlassCard(modifier = Modifier.fillMaxWidth()) {
                when (currentStep) {
                    ResetStep.INPUT_ACCOUNT -> {
                        GlassTextField(value = account, onValueChange = onAccountChange,
                            placeholder = "邮箱地址", leadingIcon = Icons.Filled.Email,
                            keyboardType = KeyboardType.Email, imeAction = ImeAction.Done)
                        Spacer(Modifier.height(20.dp))
                        BrandButton(onClick = onSendCode, text = "发送验证码", modifier = Modifier.fillMaxWidth(),
                            enabled = account.isNotBlank(), isLoading = isLoading)
                    }
                    ResetStep.INPUT_CODE -> {
                        GlassTextField(value = code, onValueChange = onCodeChange,
                            placeholder = "验证码", leadingIcon = Icons.Filled.Pin,
                            keyboardType = KeyboardType.Number, imeAction = ImeAction.Next)
                        Spacer(Modifier.height(14.dp))
                        GlassTextField(value = newPassword, onValueChange = onNewPasswordChange,
                            placeholder = "新密码", leadingIcon = Icons.Filled.Lock,
                            isPassword = !showNewPass, imeAction = ImeAction.Next,
                            trailingIcon = @Composable {
                                IconButton(onClick = { showNewPass = !showNewPass }) {
                                    Icon(if (showNewPass) Icons.Filled.VisibilityOff else Icons.Filled.Visibility, null,
                                        tint = Mist400.copy(alpha = 0.7f), modifier = Modifier.size(20.dp))
                                }
                            })
                        Spacer(Modifier.height(14.dp))
                        GlassTextField(value = confirmPassword, onValueChange = onConfirmPasswordChange,
                            placeholder = "确认新密码", leadingIcon = Icons.Filled.Lock,
                            isPassword = !showConfirmPass, isError = confirmPassword.isNotEmpty() && newPassword != confirmPassword,
                            imeAction = ImeAction.Done,
                            trailingIcon = @Composable {
                                IconButton(onClick = { showConfirmPass = !showConfirmPass }) {
                                    Icon(if (showConfirmPass) Icons.Filled.VisibilityOff else Icons.Filled.Visibility, null,
                                        tint = Mist400.copy(alpha = 0.7f), modifier = Modifier.size(20.dp))
                                }
                            })
                        Spacer(Modifier.height(20.dp))
                        BrandButton(onClick = onVerifyAndReset, text = "重置密码", modifier = Modifier.fillMaxWidth(),
                            enabled = code.isNotBlank() && newPassword.isNotBlank()
                                    && newPassword == confirmPassword && newPassword.length >= 6, isLoading = isLoading)
                    }
                }

                if (message != null) { Spacer(Modifier.height(12.dp)); Text(message, color = MirrorPrimary, fontSize = 13.sp) }
                if (error != null) { Spacer(Modifier.height(12.dp)); Text(error, color = ErrorRed, fontSize = 12.sp) }
            }

            Spacer(Modifier.height(20.dp))
            TextButton(onClick = onGoBack) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = Mirror500, modifier = Modifier.size(16.dp))
                Spacer(Modifier.width(4.dp))
                Text("返回登录", color = Mirror500, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
            Spacer(Modifier.height(40.dp))
        }
    }
}

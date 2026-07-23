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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RegisterScreen(
    account: String, password: String, nickname: String, confirmPassword: String,
    isLoading: Boolean, termsAgreed: Boolean, error: String?,
    onAccountChange: (String) -> Unit, onPasswordChange: (String) -> Unit,
    onNicknameChange: (String) -> Unit, onConfirmPasswordChange: (String) -> Unit,
    onTermsAgreedChange: (Boolean) -> Unit, onRegister: () -> Unit, onGoBack: () -> Unit
) {
    val dark = appDarkTheme()
    val textColor = if (dark) DarkTextMain else TextMain
    val subColor = if (dark) DarkTextLight else Mist400
    var showPassword by remember { mutableStateOf(false) }
    var showConfirm by remember { mutableStateOf(false) }
    var showTerms by remember { mutableStateOf(false) }
    var showPrivacy by remember { mutableStateOf(false) }

    AmbientBackground {
        Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(60.dp))

            // Back + Brand
            Row(modifier = Modifier.fillMaxWidth()) {
                IconButton(onClick = onGoBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = textColor)
                }
            }

            Icon(Icons.Filled.AutoAwesome, null, tint = MirrorPrimary, modifier = Modifier.size(48.dp))
            Spacer(Modifier.height(12.dp))
            Text("开启旅程", fontSize = 20.sp, fontWeight = FontWeight.Medium, color = textColor)
            Spacer(Modifier.height(4.dp))
            Text("创建你的专属虚拟角色", fontSize = 12.sp, color = subColor)

            Spacer(Modifier.height(32.dp))

            GlassCard(modifier = Modifier.fillMaxWidth()) {
                GlassTextField(value = account, onValueChange = onAccountChange,
                    placeholder = "邮箱地址", leadingIcon = Icons.Filled.Email,
                    keyboardType = KeyboardType.Email, imeAction = ImeAction.Next)
                Spacer(Modifier.height(14.dp))

                GlassTextField(value = nickname, onValueChange = onNicknameChange,
                    placeholder = "用户名", leadingIcon = Icons.Filled.Person,
                    imeAction = ImeAction.Next)
                Spacer(Modifier.height(14.dp))

                GlassTextField(value = password, onValueChange = onPasswordChange,
                    placeholder = "设置密码", leadingIcon = Icons.Filled.Lock,
                    isPassword = !showPassword, imeAction = ImeAction.Next,
                    trailingIcon = @Composable {
                        IconButton(onClick = { showPassword = !showPassword }) {
                            Icon(if (showPassword) Icons.Filled.VisibilityOff else Icons.Filled.Visibility, null,
                                tint = Mist400.copy(alpha = 0.7f), modifier = Modifier.size(20.dp))
                        }
                    })
                Spacer(Modifier.height(14.dp))

                GlassTextField(value = confirmPassword, onValueChange = onConfirmPasswordChange,
                    placeholder = "确认密码", leadingIcon = Icons.Filled.Lock,
                    isPassword = !showConfirm, isError = confirmPassword.isNotEmpty() && password != confirmPassword,
                    imeAction = ImeAction.Done,
                    trailingIcon = @Composable {
                        IconButton(onClick = { showConfirm = !showConfirm }) {
                            Icon(if (showConfirm) Icons.Filled.VisibilityOff else Icons.Filled.Visibility, null,
                                tint = Mist400.copy(alpha = 0.7f), modifier = Modifier.size(20.dp))
                        }
                    })

                Spacer(Modifier.height(20.dp))

                BrandButton(onClick = onRegister, text = "创建账号", modifier = Modifier.fillMaxWidth(),
                    enabled = account.isNotBlank() && password.isNotBlank() && nickname.isNotBlank()
                            && password == confirmPassword && termsAgreed, isLoading = isLoading)

                Spacer(Modifier.height(20.dp))

                Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    CircleAgreementToggle(checked = termsAgreed, onCheckedChange = onTermsAgreedChange)
                    Text("我已阅读并同意", fontSize = 11.sp, color = subColor)
                    TextButton(onClick = { showTerms = true }, contentPadding = PaddingValues(horizontal = 1.dp),
                        modifier = Modifier.defaultMinSize(minWidth = 1.dp, minHeight = 32.dp)) {
                        Text("《用户协议》", fontSize = 11.sp, color = MirrorPrimary.copy(alpha = 0.8f), maxLines = 1)
                    }
                    TextButton(onClick = { showPrivacy = true }, contentPadding = PaddingValues(horizontal = 1.dp),
                        modifier = Modifier.defaultMinSize(minWidth = 1.dp, minHeight = 32.dp)) {
                        Text("《隐私政策》", fontSize = 11.sp, color = MirrorPrimary.copy(alpha = 0.8f), maxLines = 1)
                    }
                }
                if (error != null) { Spacer(Modifier.height(8.dp)); Text(error, color = ErrorRed, fontSize = 12.sp) }
            }

            Spacer(Modifier.height(20.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("已有账号？", fontSize = 13.sp, color = subColor)
                TextButton(onClick = onGoBack) {
                    Text("登录", color = Mirror600, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                }
            }
            Spacer(Modifier.height(40.dp))
        }
    }

    if (showTerms) LegalDialog("用户协议", true) { showTerms = false }
    if (showPrivacy) LegalDialog("隐私政策", false) { showPrivacy = false }
}

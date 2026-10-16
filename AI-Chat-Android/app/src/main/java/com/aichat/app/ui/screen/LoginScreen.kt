package com.aichat.app.ui.screen

import androidx.compose.animation.*
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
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
import com.aichat.app.data.repository.LegalRepository
import com.aichat.app.ui.theme.*

@Composable
fun LoginScreen(
    account: String, password: String, isLoading: Boolean, termsAgreed: Boolean, error: String?,
    onAccountChange: (String) -> Unit, onPasswordChange: (String) -> Unit,
    onTermsAgreedChange: (Boolean) -> Unit, onLogin: () -> Unit,
    onGoRegister: () -> Unit, onGoForgotPassword: () -> Unit
) {
    val dark = appDarkTheme()
    val textColor = if (dark) DarkTextMain else TextMain
    val subColor = if (dark) DarkTextLight else Mist400
    var showPassword by remember { mutableStateOf(false) }
    var showTerms by remember { mutableStateOf(false) }
    var showPrivacy by remember { mutableStateOf(false) }

    AmbientBackground {
        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(Modifier.height(80.dp))

            // Brand (CSS: logo-breathe)
            Icon(Icons.Filled.AutoAwesome, null, tint = MirrorPrimary, modifier = Modifier.size(56.dp))
            Spacer(Modifier.height(12.dp))
            Text("镜", fontSize = 36.sp, fontWeight = FontWeight.Light, letterSpacing = 8.sp, color = textColor)
            Spacer(Modifier.height(4.dp))
            Text("MIRROR YOUR SOUL", fontSize = 12.sp, fontWeight = FontWeight.Light, letterSpacing = 5.sp, color = Mirror500)

            Spacer(Modifier.height(40.dp))

            // Glass Card
            GlassCard(modifier = Modifier.fillMaxWidth()) {
                Text("欢迎回来", fontSize = 20.sp, fontWeight = FontWeight.Medium,
                    color = textColor, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
                Spacer(Modifier.height(32.dp))

                GlassTextField(value = account, onValueChange = onAccountChange,
                    placeholder = "邮箱地址", leadingIcon = Icons.Filled.Email,
                    keyboardType = KeyboardType.Email, imeAction = ImeAction.Next)
                Spacer(Modifier.height(16.dp))

                GlassTextField(value = password, onValueChange = onPasswordChange,
                    placeholder = "密码", leadingIcon = Icons.Filled.Lock,
                    isPassword = !showPassword, imeAction = ImeAction.Done,
                    trailingIcon = @Composable {
                        IconButton(onClick = { showPassword = !showPassword }) {
                            Icon(if (showPassword) Icons.Filled.VisibilityOff else Icons.Filled.Visibility,
                                null, tint = Mist400.copy(alpha = 0.7f), modifier = Modifier.size(20.dp))
                        }
                    })

                Spacer(Modifier.height(8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = onGoForgotPassword) {
                        Text("忘记密码？", color = Mirror500, fontSize = 13.sp, fontWeight = FontWeight.Medium)
                    }
                }
                Spacer(Modifier.height(8.dp))

                BrandButton(onClick = onLogin, text = "登录", modifier = Modifier.fillMaxWidth(),
                    enabled = account.isNotBlank() && password.isNotBlank() && termsAgreed, isLoading = isLoading)

                Spacer(Modifier.height(24.dp))

                // Terms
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
                Text("还没有账号？", fontSize = 13.sp, color = subColor)
                TextButton(onClick = onGoRegister) {
                    Text("注册", color = Mirror600, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                }
            }

            Spacer(Modifier.height(40.dp))
            Text("Mirror · Memory · Emotion · Dream", fontSize = 11.sp,
                color = subColor.copy(alpha = 0.6f), letterSpacing = 3.sp, fontWeight = FontWeight.Light)
            Spacer(Modifier.height(32.dp))
        }
    }

    if (showTerms) LegalDialog("用户协议", true) { showTerms = false }
    if (showPrivacy) LegalDialog("隐私政策", false) { showPrivacy = false }
}

@Composable
fun CircleAgreementToggle(checked: Boolean, onCheckedChange: (Boolean) -> Unit) {
    Surface(
        onClick = { onCheckedChange(!checked) },
        modifier = Modifier.size(24.dp),
        shape = CircleShape,
        color = if (checked) MirrorPrimary.copy(alpha = 0.16f) else Color.Transparent,
        border = androidx.compose.foundation.BorderStroke(
            1.6.dp,
            if (checked) MirrorPrimary else Mist400.copy(alpha = 0.65f)
        )
    ) {
        Box(contentAlignment = Alignment.Center) {
            if (checked) {
                Icon(Icons.Filled.Check, null, tint = MirrorPrimary, modifier = Modifier.size(15.dp))
            }
        }
    }
    Spacer(Modifier.width(8.dp))
}

@Composable
fun LegalDialog(title: String, isTerms: Boolean, onDismiss: () -> Unit) {
    var content by remember { mutableStateOf("加载中…") }
    LaunchedEffect(Unit) {
        try {
            val repo = LegalRepository()
            val r = if (isTerms) repo.getTerms() else repo.getPrivacy()
            r.fold(onSuccess = { content = it.content }, onFailure = { content = "加载失败: ${it.message}" })
        } catch (e: Exception) { content = "加载失败: ${e.message}" }
    }
    AlertDialog(onDismissRequest = onDismiss, title = { Text(title, fontWeight = FontWeight.Bold) },
        containerColor = if (appDarkTheme()) MirrorCardBgDark else MirrorCardBg,
        text = {
            Column(modifier = Modifier.heightIn(max = 400.dp).verticalScroll(rememberScrollState())) {
                Text(content, fontSize = 13.sp)
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("关闭") } }
    )
}

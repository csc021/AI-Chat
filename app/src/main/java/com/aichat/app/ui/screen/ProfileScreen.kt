package com.aichat.app.ui.screen

import android.net.Uri
import com.aichat.app.BuildConfig
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.rememberAsyncImagePainter
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.ui.theme.*
import com.aichat.app.viewmodel.FavoriteMessage

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProfileScreen(
    nickname: String, phone: String, email: String, avatar: String = "",
    conversationCount: Int = 0, usageDays: Int = 0, favoriteCount: Int = 0,
    isLoading: Boolean, uploadingAvatar: Boolean = false,
    message: String?, error: String?,
    showEditDialog: Boolean, editField: String, editValue: String,
    showPasswordDialog: Boolean, oldPassword: String, newPassword: String, confirmNewPassword: String,
    showThemeDialog: Boolean = false, themeMode: String = "system", pendingThemeMode: String = themeMode,
    showApiDialog: Boolean = false, apiKey: String = "",
    showFavoritesDialog: Boolean = false, favoriteMessages: List<FavoriteMessage> = emptyList(),
    showNotificationsDialog: Boolean = false,
    notificationsEnabled: Boolean = true, replyNotifications: Boolean = true, productNotifications: Boolean = false,
    showPrivacyDialog: Boolean = false,
    showHelpDialog: Boolean = false, feedbackContact: String = "", feedbackContent: String = "",
    onEditClick: (String) -> Unit, onEditValueChange: (String) -> Unit,
    onEditSave: () -> Unit, onEditDismiss: () -> Unit,
    onChangePasswordClick: () -> Unit, onOldPasswordChange: (String) -> Unit,
    onNewPasswordChange: (String) -> Unit, onConfirmNewPasswordChange: (String) -> Unit,
    onChangePasswordSave: () -> Unit, onPasswordDialogDismiss: () -> Unit,
    onThemeClick: () -> Unit, onThemeModeChange: (String) -> Unit, onThemeConfirm: () -> Unit, onThemeDismiss: () -> Unit,
    onApiSettingsClick: () -> Unit, onApiKeyChange: (String) -> Unit, onApiSave: () -> Unit, onApiDismiss: () -> Unit,
    onFavoritesClick: () -> Unit = {}, onFavoritesDismiss: () -> Unit = {},
    onNotificationsClick: () -> Unit = {}, onNotificationsDismiss: () -> Unit = {},
    onNotificationsEnabledChange: (Boolean) -> Unit = {}, onReplyNotificationsChange: (Boolean) -> Unit = {},
    onProductNotificationsChange: (Boolean) -> Unit = {},
    onPrivacyClick: () -> Unit = {}, onPrivacyDismiss: () -> Unit = {},
    onDeleteAllChats: () -> Unit = {}, onDeleteAccount: () -> Unit = {},
    onCheckUpdate: () -> Unit = {},
    onHelpClick: () -> Unit = {}, onHelpDismiss: () -> Unit = {},
    onFeedbackContactChange: (String) -> Unit = {}, onFeedbackContentChange: (String) -> Unit = {},
    onSubmitFeedback: () -> Unit = {},
    onAvatarSelected: ((Uri) -> Unit)? = null, onGoBack: () -> Unit,
    onChatHistoryClick: () -> Unit = {}, onAboutClick: () -> Unit = {},
    onLogout: () -> Unit = {}
) {
    val dark = appDarkTheme()
    val headerColor = if (dark) Color.White.copy(alpha = 0.88f) else Mirror700
    val primaryTextColor = if (dark) Color.White else Mirror700
    val secondaryTextColor = if (dark) Color.White.copy(alpha = 0.50f) else Mirror300
    val profileCardBg = if (dark) MirrorPrimary.copy(alpha = 0.10f) else MirrorPrimary.copy(alpha = 0.10f)
    val profileCardBorder = if (dark) Color.White.copy(alpha = 0.12f) else Color.White.copy(alpha = 0.58f)
    val dialogBg = if (dark) MirrorCardBgDark else MirrorCardBg
    val dialogTitleColor = if (dark) Color.White else MirrorTextPrimary
    val dialogTextColor = if (dark) Color.White.copy(alpha = 0.86f) else MirrorTextPrimary
    val dialogMutedColor = if (dark) Color.White.copy(alpha = 0.55f) else MirrorTextSecondary
    val imagePickerLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()) { uri -> uri?.let { onAvatarSelected?.invoke(it) } }

    DarkPurpleBackground {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            // ── Header ──
            Row(Modifier.fillMaxWidth().padding(top = 48.dp).padding(horizontal = 8.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onGoBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = headerColor)
                }
                Text("个人中心", fontSize = 18.sp, fontWeight = FontWeight.SemiBold,
                    color = headerColor, modifier = Modifier.weight(1f))
            }

            // ── User Info Glass Card ──
            Box(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 8.dp)
                .clip(RoundedCornerShape(24.dp))
                .background(profileCardBg)
                .border(1.dp, profileCardBorder, RoundedCornerShape(24.dp))
                .padding(24.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    // Avatar with glow ring
                    Box(Modifier.size(96.dp).padding(3.dp)) {
                        Box(Modifier.fillMaxSize().clip(CircleShape)
                            .background(Brush.radialGradient(listOf(
                                MirrorPrimary.copy(alpha = 0.2f), MirrorPrimary.copy(alpha = 0.05f), Color.Transparent))))
                        Box(Modifier.fillMaxSize().padding(4.dp).clip(CircleShape)
                            .background(MirrorPrimary.copy(alpha = 0.08f))
                            .border(2.dp, Mirror400.copy(alpha = 0.3f), CircleShape)
                            .clickable { imagePickerLauncher.launch(arrayOf("image/*")) },
                            contentAlignment = Alignment.Center) {
                            if (uploadingAvatar) {
                                CircularProgressIndicator(Modifier.size(28.dp), color = Mirror400)
                            } else {
                                val url = resolveAvatarUrl(avatar)
                                if (url.isNotEmpty()) {
                                    Image(rememberAsyncImagePainter(model = url), "头像",
                                        Modifier.fillMaxSize().clip(CircleShape), contentScale = ContentScale.Crop)
                                } else {
                                    Icon(Icons.Filled.Person, null, Modifier.size(40.dp),
                                        tint = if (dark) Color.White.copy(alpha = 0.6f) else Mirror300)
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                    // Username
                    Text(nickname.ifBlank { "用户" }, fontSize = 22.sp, fontWeight = FontWeight.Bold,
                        color = primaryTextColor, textAlign = TextAlign.Center)
                    Spacer(Modifier.height(2.dp))
                    // User ID + days
                    Text("ID: mirror_8472 · 与镜相伴的第 ${usageDays} 天",
                        fontSize = 12.sp, color = secondaryTextColor,
                        fontWeight = FontWeight.Light, textAlign = TextAlign.Center)
                    Spacer(Modifier.height(16.dp))
                    // Edit Profile button
                    Button(onClick = { onEditClick("nickname") },
                        modifier = Modifier.fillMaxWidth().height(52.dp),
                        shape = RoundedCornerShape(26.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color.Transparent,
                            disabledContainerColor = Color.Transparent),
                        contentPadding = PaddingValues(0.dp)
                    ) {
                        Box(Modifier.fillMaxSize().background(
                            Brush.linearGradient(listOf(Mirror500, Mirror700, Mirror800),
                                start = androidx.compose.ui.geometry.Offset.Zero,
                                end = androidx.compose.ui.geometry.Offset.Infinite),
                            RoundedCornerShape(26.dp)),
                            contentAlignment = Alignment.Center) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Filled.Edit, null, tint = Color.White, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(8.dp))
                                Text("编辑资料", color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                            }
                        }
                    }
                }
            }

            Spacer(Modifier.height(8.dp))

            // ── Stats Row ──
            Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                DarkStatCard("${conversationCount}", "对话次数", Modifier.weight(1f))
                DarkStatCard("${usageDays}", "使用天数", Modifier.weight(1f))
                DarkStatCard("${favoriteCount}", "收藏消息", Modifier.weight(1f))
            }

            Spacer(Modifier.height(20.dp))

            // ── Menu Items ──
            Column(Modifier.padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                // 我的收藏
                DarkGlassMenuItem(onClick = onFavoritesClick,
                    icon = Icons.Filled.Favorite, label = "我的收藏")
                // 主题设置 - with current mode
                DarkGlassMenuItem(onClick = onThemeClick,
                    icon = Icons.Filled.DarkMode, label = "主题设置",
                    trailing = {
                        Text(when (themeMode) {
                            "light" -> "浅色"; "dark" -> "深色"; else -> "跟随系统"
                        }, fontSize = 12.sp, color = secondaryTextColor)
                    })
                // 通知设置
                DarkGlassMenuItem(onClick = onNotificationsClick,
                    icon = Icons.Filled.Notifications, label = "通知设置")
                // 隐私设置
                DarkGlassMenuItem(onClick = onPrivacyClick,
                    icon = Icons.Filled.Security, label = "隐私设置")
                // API设置
                DarkGlassMenuItem(onClick = onApiSettingsClick,
                    icon = Icons.Filled.Api, label = "API设置")
                DarkGlassMenuItem(onClick = onCheckUpdate,
                    icon = Icons.Filled.SystemUpdate, label = "检查更新")
                // 帮助与反馈
                DarkGlassMenuItem(onClick = onHelpClick,
                    icon = Icons.Filled.Help, label = "帮助与反馈")
                // 关于「镜」 - PRESSED state
                DarkGlassMenuItem(onClick = onAboutClick,
                    icon = Icons.Filled.Favorite, label = "关于「镜」",
                    itemState = MenuItemState.PRESSED)

                Spacer(Modifier.height(8.dp))

                // 退出登录 - destructive
                DarkGlassMenuItem(onClick = onLogout,
                    icon = Icons.Filled.Logout, label = "退出登录", destructive = true)
            }

            // ── Messages ──
            if (message != null) {
                Text(message, Modifier.fillMaxWidth().padding(top = 16.dp, start = 20.dp, end = 20.dp),
                    color = Mirror400, fontSize = 13.sp, textAlign = TextAlign.Center)
            }
            if (error != null) {
                Text(error, Modifier.fillMaxWidth().padding(top = 16.dp, start = 20.dp, end = 20.dp),
                    color = MirrorError, fontSize = 12.sp, textAlign = TextAlign.Center)
            }

            Spacer(Modifier.height(16.dp))

            // ── Footer ──
            Text("镜 Mirror v${BuildConfig.VERSION_NAME}", Modifier.fillMaxWidth(),
                textAlign = TextAlign.Center, fontSize = 12.sp,
                color = secondaryTextColor, fontWeight = FontWeight.Light)
            Text("Mirror · Memory · Emotion · Dream",
                Modifier.fillMaxWidth().padding(top = 4.dp, bottom = 32.dp),
                textAlign = TextAlign.Center, fontSize = 10.sp, letterSpacing = 2.sp,
                color = secondaryTextColor.copy(alpha = 0.65f), fontWeight = FontWeight.Light)
        }
    }

    // ═══════ Edit Dialog ═══════
    if (showEditDialog) {
        AlertDialog(onDismissRequest = onEditDismiss,
            containerColor = dialogBg,
            title = {
                Text(when (editField) {
                    "nickname" -> "修改昵称"; "phone" -> "修改手机号"; "email" -> "修改邮箱"; else -> "编辑"
                }, color = dialogTitleColor, fontWeight = FontWeight.Bold)
            },
            text = {
                Column {
                    OutlinedTextField(value = editValue, onValueChange = onEditValueChange,
                        label = {
                            Text(when (editField) {
                                "nickname" -> "新昵称"; "phone" -> "新手机号"; "email" -> "新邮箱"; else -> ""
                            }, color = dialogMutedColor)
                        },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                        colors = darkTextFieldColors())
                    Spacer(Modifier.height(12.dp))
                    // Change Password button inside edit dialog
                    OutlinedButton(onClick = {
                        onEditDismiss()
                        onChangePasswordClick()
                    }, modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = Mirror400),
                        border = androidx.compose.foundation.BorderStroke(1.dp, Mirror400.copy(alpha = 0.3f))) {
                        Icon(Icons.Filled.Lock, null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("修改密码", color = Mirror400)
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = onEditSave, enabled = editValue.isNotBlank()) {
                    Text("保存", color = Mirror400)
                }
            },
            dismissButton = { TextButton(onClick = onEditDismiss) { Text("取消", color = dialogMutedColor) } })
    }

    // ═══════ Password Dialog ═══════
    if (showPasswordDialog) {
        AlertDialog(onDismissRequest = onPasswordDialogDismiss,
            containerColor = dialogBg,
            title = { Text("修改密码", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    OutlinedTextField(oldPassword, onOldPasswordChange,
                        label = { Text("原密码", color = dialogMutedColor) },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                        visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation(),
                        colors = darkTextFieldColors())
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(newPassword, onNewPasswordChange,
                        label = { Text("新密码", color = dialogMutedColor) },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                        visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation(),
                        colors = darkTextFieldColors())
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(confirmNewPassword, onConfirmNewPasswordChange,
                        label = { Text("确认新密码", color = dialogMutedColor) },
                        singleLine = true,
                        isError = confirmNewPassword.isNotEmpty() && newPassword != confirmNewPassword,
                        modifier = Modifier.fillMaxWidth(),
                        visualTransformation = androidx.compose.ui.text.input.PasswordVisualTransformation(),
                        colors = darkTextFieldColors())
                }
            },
            confirmButton = {
                TextButton(onClick = onChangePasswordSave,
                    enabled = oldPassword.isNotBlank() && newPassword.isNotBlank()
                            && newPassword == confirmNewPassword && newPassword.length >= 6) {
                    Text("确认修改", color = Mirror400)
                }
            },
            dismissButton = { TextButton(onClick = onPasswordDialogDismiss) { Text("取消", color = dialogMutedColor) } })
    }

    // ═══════ Theme Settings Dialog ═══════
    if (showThemeDialog) {
        AlertDialog(onDismissRequest = onThemeDismiss,
            containerColor = dialogBg,
            title = { Text("主题设置", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    listOf(
                        Triple("light", "浅色", "使用浅色主题"),
                        Triple("dark", "深色", "使用深色主题"),
                        Triple("system", "跟随系统", "根据系统设置自动切换")
                    ).forEach { (mode, label, desc) ->
                        Row(Modifier.fillMaxWidth().clickable { onThemeModeChange(mode) }.padding(vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            RadioButton(selected = pendingThemeMode == mode,
                                onClick = { onThemeModeChange(mode) },
                                colors = RadioButtonDefaults.colors(selectedColor = Mirror400))
                            Spacer(Modifier.width(8.dp))
                            Column {
                                Text(label, color = dialogTextColor, fontSize = 15.sp, fontWeight = FontWeight.Medium)
                                Text(desc, fontSize = 12.sp, color = dialogMutedColor)
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = onThemeConfirm) { Text("确定", color = Mirror400) } },
            dismissButton = { TextButton(onClick = onThemeDismiss) { Text("取消", color = dialogMutedColor) } })
    }

    // ═══════ API Settings Dialog ═══════
    if (showApiDialog) {
        AlertDialog(onDismissRequest = onApiDismiss,
            containerColor = dialogBg,
            title = { Text("API 设置", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    Text("输入您的聊天模型 API Key，使用自己的模型额度进行对话。",
                        fontSize = 12.sp, color = dialogMutedColor)
                    Spacer(Modifier.height(12.dp))
                    OutlinedTextField(value = apiKey, onValueChange = onApiKeyChange,
                        label = { Text("API Key", color = dialogMutedColor) },
                        singleLine = true, modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("sk-...", color = dialogMutedColor.copy(alpha = 0.65f)) },
                        colors = darkTextFieldColors())
                }
            },
            confirmButton = { TextButton(onClick = onApiSave, enabled = apiKey.isNotBlank()) {
                Text("保存", color = Mirror400)
            }},
            dismissButton = { TextButton(onClick = onApiDismiss) { Text("取消", color = dialogMutedColor) } })
    }

    if (showFavoritesDialog) {
        AlertDialog(onDismissRequest = onFavoritesDismiss,
            containerColor = dialogBg,
            title = { Text("我的收藏", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column(Modifier.heightIn(max = 420.dp).verticalScroll(rememberScrollState())) {
                    if (favoriteMessages.isEmpty()) {
                        Text("暂无收藏消息", color = dialogMutedColor, fontSize = 14.sp)
                    } else {
                        favoriteMessages.forEach { item ->
                            Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
                                Text(if (item.role == "user") "我" else "角色",
                                    color = Mirror400, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                Text(item.content, color = dialogTextColor, fontSize = 14.sp)
                                HorizontalDivider(Modifier.padding(top = 8.dp), color = dialogMutedColor.copy(alpha = 0.18f))
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = onFavoritesDismiss) { Text("关闭", color = Mirror400) } })
    }

    if (showNotificationsDialog) {
        AlertDialog(onDismissRequest = onNotificationsDismiss,
            containerColor = dialogBg,
            title = { Text("通知设置", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    SettingSwitchRow("启用通知", "控制应用内通知偏好", notificationsEnabled, onNotificationsEnabledChange)
                    SettingSwitchRow("回复提醒", "角色回复完成后提醒", replyNotifications, onReplyNotificationsChange, notificationsEnabled)
                    SettingSwitchRow("产品更新", "接收功能更新与公告", productNotifications, onProductNotificationsChange, notificationsEnabled)
                }
            },
            confirmButton = { TextButton(onClick = onNotificationsDismiss) { Text("完成", color = Mirror400) } })
    }

    if (showPrivacyDialog) {
        AlertDialog(onDismissRequest = onPrivacyDismiss,
            containerColor = dialogBg,
            title = { Text("隐私设置", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("删除操作不可撤销，请确认后再继续。", color = dialogMutedColor, fontSize = 13.sp)
                    OutlinedButton(onClick = onDeleteAllChats, modifier = Modifier.fillMaxWidth(),
                        border = androidx.compose.foundation.BorderStroke(1.dp, MirrorError.copy(alpha = 0.45f))) {
                        Icon(Icons.Filled.DeleteSweep, null, tint = MirrorError, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("删除全部聊天记录", color = MirrorError)
                    }
                    Button(onClick = onDeleteAccount, modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.buttonColors(containerColor = MirrorError)) {
                        Icon(Icons.Filled.DeleteForever, null, tint = Color.White, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("注销账号并删除数据", color = Color.White)
                    }
                }
            },
            confirmButton = { TextButton(onClick = onPrivacyDismiss) { Text("关闭", color = Mirror400) } })
    }

    if (showHelpDialog) {
        AlertDialog(onDismissRequest = onHelpDismiss,
            containerColor = dialogBg,
            title = { Text("帮助与反馈", color = dialogTitleColor, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    Text("描述你遇到的问题或建议。", color = dialogMutedColor, fontSize = 12.sp)
                    Spacer(Modifier.height(12.dp))
                    OutlinedTextField(feedbackContact, onFeedbackContactChange,
                        label = { Text("联系方式（选填）", color = dialogMutedColor) },
                        singleLine = true, modifier = Modifier.fillMaxWidth(), colors = darkTextFieldColors())
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(feedbackContent, onFeedbackContentChange,
                        label = { Text("反馈内容", color = dialogMutedColor) },
                        minLines = 4, modifier = Modifier.fillMaxWidth(), colors = darkTextFieldColors())
                }
            },
            confirmButton = {
                TextButton(onClick = onSubmitFeedback, enabled = feedbackContent.isNotBlank()) {
                    Text("提交", color = Mirror400)
                }
            },
            dismissButton = { TextButton(onClick = onHelpDismiss) { Text("取消", color = dialogMutedColor) } })
    }
}

@Composable
private fun SettingSwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    enabled: Boolean = true
) {
    val dark = appDarkTheme()
    val titleColor = if (dark) Color.White.copy(alpha = 0.9f) else MirrorTextPrimary
    val subtitleColor = if (dark) Color.White.copy(alpha = 0.42f) else MirrorTextSecondary
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(title, color = titleColor.copy(alpha = if (enabled) 1f else 0.42f), fontSize = 15.sp)
            Text(subtitle, color = subtitleColor.copy(alpha = if (enabled) 1f else 0.45f), fontSize = 12.sp)
        }
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            enabled = enabled,
            colors = SwitchDefaults.colors(checkedThumbColor = Color.White, checkedTrackColor = MirrorPrimary)
        )
    }
}

@Composable
private fun darkTextFieldColors(): TextFieldColors {
    val dark = appDarkTheme()
    val textColor = if (dark) Color.White else MirrorTextPrimary
    val mutedColor = if (dark) Color.White.copy(alpha = 0.55f) else MirrorTextSecondary
    val containerColor = if (dark) Color.White.copy(alpha = 0.05f) else Color.White.copy(alpha = 0.45f)
    return OutlinedTextFieldDefaults.colors(
    focusedTextColor = textColor,
    unfocusedTextColor = textColor.copy(alpha = 0.82f),
    cursorColor = Mirror400,
    focusedBorderColor = Mirror400.copy(alpha = 0.5f),
    unfocusedBorderColor = mutedColor.copy(alpha = 0.35f),
    focusedLabelColor = Mirror400.copy(alpha = 0.7f),
    unfocusedLabelColor = mutedColor,
    focusedContainerColor = containerColor,
    unfocusedContainerColor = containerColor.copy(alpha = if (dark) 0.03f else 0.35f)
    )
}

private fun resolveAvatarUrl(avatar: String): String {
    return BackendUrlResolver.resolve(avatar).orEmpty()
}

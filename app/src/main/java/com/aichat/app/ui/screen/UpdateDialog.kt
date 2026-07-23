package com.aichat.app.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.aichat.app.data.model.UpdateCheckResponse
import com.aichat.app.ui.theme.*

/**
 * 在线升级对话框
 *
 * 展示: 版本号 + 更新日志 + 下载进度条 + 操作按钮
 * 强制更新时不可关闭。
 */
@Composable
fun UpdateDialog(
    updateInfo: UpdateCheckResponse,
    downloadProgress: Int = 0,        // 0-100, -1 表示未开始下载
    isDownloading: Boolean = false,
    onDownload: () -> Unit = {},
    onInstallNow: (String) -> Unit = {},  // 已下载完成，传入文件路径
    onDismiss: () -> Unit = {}
) {
    val dark = appDarkTheme()

    Dialog(
        onDismissRequest = {
            if (!updateInfo.forceUpdate) onDismiss()
        },
        properties = DialogProperties(
            dismissOnBackPress = !updateInfo.forceUpdate,
            dismissOnClickOutside = !updateInfo.forceUpdate
        )
    ) {
        Surface(
            shape = RoundedCornerShape(28.dp),
            color = if (dark) MirrorCardBgDark else MirrorCardBg,
            tonalElevation = 6.dp
        ) {
            Column(
                modifier = Modifier.padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                // 标题
                Text(
                    text = if (updateInfo.forceUpdate) "重要更新" else "发现新版本",
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (dark) Mirror100 else Mirror900
                )

                Spacer(Modifier.height(12.dp))

                // 版本号
                Text(
                    text = "v${updateInfo.latestVersion}",
                    fontSize = 32.sp,
                    fontWeight = FontWeight.Bold,
                    color = MirrorPrimary
                )

                if (updateInfo.fileSize > 0) {
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = formatFileSize(updateInfo.fileSize),
                        fontSize = 12.sp,
                        color = Mirror400
                    )
                }

                Spacer(Modifier.height(16.dp))

                // 更新日志
                if (updateInfo.releaseNotes.isNotBlank()) {
                    Surface(
                        shape = RoundedCornerShape(16.dp),
                        color = if (dark) DarkBgMid.copy(alpha = 0.5f) else Mirror50,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(16.dp)) {
                            Text(
                                text = "更新内容",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Mirror700
                            )
                            Spacer(Modifier.height(8.dp))
                            Text(
                                text = updateInfo.releaseNotes,
                                fontSize = 13.sp,
                                color = Mirror500,
                                lineHeight = 20.sp
                            )
                        }
                    }
                }

                Spacer(Modifier.height(16.dp))

                // 下载进度条
                if (isDownloading && downloadProgress >= 0) {
                    Column(Modifier.fillMaxWidth()) {
                        LinearProgressIndicator(
                            progress = { downloadProgress / 100f },
                            modifier = Modifier.fillMaxWidth().height(8.dp),
                            color = MirrorPrimary,
                            trackColor = if (dark) DarkBgMid else Mirror100,
                        )
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = "下载中 $downloadProgress%",
                            fontSize = 12.sp,
                            color = Mirror400,
                            modifier = Modifier.fillMaxWidth(),
                            textAlign = TextAlign.Center
                        )
                    }
                    Spacer(Modifier.height(16.dp))
                }

                // 按钮区
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    if (!updateInfo.forceUpdate) {
                        // 普通更新: 稍后提醒
                        OutlinedButton(
                            onClick = onDismiss,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(14.dp),
                            enabled = !isDownloading
                        ) {
                            Text("稍后提醒")
                        }
                    }

                    // 下载 / 更新按钮
                    Button(
                        onClick = onDownload,
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(14.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MirrorPrimary,
                            contentColor = Color.White
                        ),
                        enabled = !isDownloading
                    ) {
                        if (isDownloading) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(18.dp),
                                color = Color.White,
                                strokeWidth = 2.dp
                            )
                            Spacer(Modifier.width(8.dp))
                            Text("下载中…")
                        } else {
                            Text("立即更新")
                        }
                    }
                }

                // 强制更新提示
                if (updateInfo.forceUpdate) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = "此版本为重要安全更新，必须升级后才能继续使用",
                        fontSize = 11.sp,
                        color = Mirror400,
                        textAlign = TextAlign.Center
                    )
                }
            }
        }
    }
}

/**
 * 格式化文件大小
 */
private fun formatFileSize(bytes: Int): String {
    return when {
        bytes >= 1024 * 1024 -> "${bytes / (1024 * 1024)} MB"
        bytes >= 1024 -> "${bytes / 1024} KB"
        else -> "$bytes B"
    }
}

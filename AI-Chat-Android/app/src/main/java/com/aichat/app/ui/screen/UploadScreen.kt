package com.aichat.app.ui.screen

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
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
import coil.compose.rememberAsyncImagePainter
import com.aichat.app.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun UploadScreen(
    personaName: String,
    isUploading: Boolean,
    selectedFileName: String?,
    selectedAvatarUri: Uri? = null,
    uploadError: String?,
    consentAgreed: Boolean,
    onNameChange: (String) -> Unit,
    onConsentChange: (Boolean) -> Unit,
    onSelectFile: () -> Unit,
    onUpload: (Uri) -> Unit,
    onAvatarSelected: ((Uri) -> Unit)? = null,
    selectedUri: Uri?,
    onCancel: () -> Unit = {}
) {
    val dark = appDarkTheme()
    val textColor = if (dark) DarkTextMain else TextMain
    val subColor = if (dark) DarkTextLight else Mist500
    val cardColor = if (dark) MirrorCardBgDark else MirrorCardBg
    val panelColor = if (dark) MirrorPrimary.copy(alpha = 0.10f) else Mirror100.copy(alpha = 0.62f)
    val avatarPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        uri?.let { onAvatarSelected?.invoke(it) }
    }
    AmbientBackground {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .navigationBarsPadding()
                .imePadding()
                .padding(horizontal = 18.dp, vertical = 22.dp),
            contentAlignment = Alignment.Center
        ) {
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .widthIn(max = 360.dp)
                    .heightIn(max = 620.dp),
                shape = RoundedCornerShape(24.dp),
                colors = CardDefaults.cardColors(containerColor = cardColor),
                border = androidx.compose.foundation.BorderStroke(
                    1.dp,
                    if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.72f)
                ),
                elevation = CardDefaults.cardElevation(defaultElevation = 10.dp)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .verticalScroll(rememberScrollState())
                        .padding(20.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Row(
                        Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "上传聊天记录",
                            color = textColor,
                            fontWeight = FontWeight.Bold,
                            style = MaterialTheme.typography.titleMedium,
                            modifier = Modifier.weight(1f)
                        )
                        IconButton(onClick = onCancel, modifier = Modifier.size(32.dp)) {
                            Icon(Icons.Default.Close, "关闭", tint = subColor, modifier = Modifier.size(18.dp))
                        }
                    }

                    Spacer(modifier = Modifier.height(8.dp))

                    Text(
                        text = "上传聊天记录，AI 自动分析人格并创建角色",
                        style = MaterialTheme.typography.bodyMedium,
                        textAlign = TextAlign.Center,
                        color = subColor
                    )

                    Spacer(modifier = Modifier.height(16.dp))

                    OutlinedTextField(
                        value = personaName,
                        onValueChange = onNameChange,
                        label = { Text("角色名称") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !isUploading,
                        shape = RoundedCornerShape(12.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = MirrorPrimary.copy(alpha = 0.55f),
                            unfocusedBorderColor = Mirror300.copy(alpha = if (dark) 0.30f else 0.55f),
                            cursorColor = MirrorPrimary
                        )
                    )

                    Spacer(modifier = Modifier.height(12.dp))

                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = panelColor,
                        border = androidx.compose.foundation.BorderStroke(
                            1.dp,
                            if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.65f)
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(54.dp)
                                    .clip(CircleShape)
                                    .background(MirrorPrimary.copy(alpha = 0.12f))
                                    .clickable(enabled = !isUploading) {
                                        avatarPickerLauncher.launch(arrayOf("image/*"))
                                    },
                                contentAlignment = Alignment.Center
                            ) {
                                if (selectedAvatarUri != null) {
                                    Image(
                                        painter = rememberAsyncImagePainter(model = selectedAvatarUri),
                                        contentDescription = "头像",
                                        modifier = Modifier.fillMaxSize().clip(CircleShape),
                                        contentScale = ContentScale.Crop
                                    )
                                } else {
                                    Icon(
                                        Icons.Default.Person,
                                        contentDescription = null,
                                        tint = MirrorPrimary,
                                        modifier = Modifier.size(28.dp)
                                    )
                                }
                            }
                            Column(Modifier.weight(1f)) {
                                Text("角色头像", color = textColor, fontWeight = FontWeight.SemiBold)
                                Text("点击头像上传", style = MaterialTheme.typography.labelSmall, color = subColor)
                            }
                            Icon(Icons.Default.AddAPhoto, null, tint = MirrorPrimary, modifier = Modifier.size(20.dp))
                        }
                    }

                    Spacer(modifier = Modifier.height(12.dp))

                    Surface(
                        onClick = onSelectFile,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        color = panelColor,
                        border = androidx.compose.foundation.BorderStroke(
                            1.dp,
                            if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.65f)
                        ),
                        enabled = !isUploading
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                            Icon(Icons.Default.FolderOpen, contentDescription = null, tint = MirrorPrimary)
                            Column(Modifier.weight(1f)) {
                        Text(
                                    selectedFileName ?: "选择聊天记录文件",
                                    color = textColor,
                                    fontWeight = FontWeight.SemiBold,
                                    maxLines = 1
                        )
                                Text("TXT / HTML / DOCX / DOC，最大 10MB", color = subColor, style = MaterialTheme.typography.labelSmall)
                            }
                            Icon(Icons.Default.KeyboardArrowRight, contentDescription = null, tint = subColor)
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        CircleAgreementToggle(
                            checked = consentAgreed,
                            onCheckedChange = { if (!isUploading) onConsentChange(it) }
                        )
                        Text(
                            text = "我确认已获得所有对话方的明示书面同意，\n方可上传其发言内容",
                            style = MaterialTheme.typography.bodySmall,
                            color = subColor,
                            modifier = Modifier.weight(1f)
                        )
                    }

                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = if (dark) MirrorPrimary.copy(alpha = 0.08f) else MirrorCardBg
                        ),
                        shape = RoundedCornerShape(14.dp)
                    ) {
                        Text(
                            text = "隐私提示：上传的聊天记录仅用于本地化语气学习，" +
                                   "身份证号、银行卡号、手机号等敏感信息将自动脱敏处理。" +
                                   "原始记录不会存储在云端。",
                            style = MaterialTheme.typography.labelSmall,
                            color = subColor,
                            modifier = Modifier.padding(12.dp)
                        )
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        OutlinedButton(
                            onClick = onCancel,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(14.dp)
                        ) {
                            Text("取消")
                        }
                        Button(
                            onClick = { selectedUri?.let { onUpload(it) } },
                            enabled = selectedUri != null && !isUploading && consentAgreed,
                            modifier = Modifier.weight(1.35f),
                            shape = RoundedCornerShape(14.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = MirrorPrimary)
                        ) {
                            if (isUploading) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(20.dp),
                                    color = MaterialTheme.colorScheme.onPrimary
                                )
                            } else {
                                Text("创建角色")
                            }
                        }
                    }

                    if (uploadError != null) {
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            text = uploadError,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
        }
    }
}

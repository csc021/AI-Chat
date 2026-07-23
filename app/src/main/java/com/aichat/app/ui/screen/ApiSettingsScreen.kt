package com.aichat.app.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.ui.theme.DarkPurpleBackground
import com.aichat.app.ui.theme.MirrorCardBg
import com.aichat.app.ui.theme.MirrorCardBgDark
import com.aichat.app.ui.theme.Mirror400
import com.aichat.app.ui.theme.Mirror700
import com.aichat.app.ui.theme.appDarkTheme
import com.aichat.app.viewmodel.ApiSettingsUiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ApiSettingsScreen(
    state: ApiSettingsUiState,
    onProviderChange: (String) -> Unit,
    onEndpointChange: (String) -> Unit,
    onApiKeyChange: (String) -> Unit,
    onModelChange: (String) -> Unit,
    onToggleApiKey: () -> Unit,
    onRefresh: () -> Unit,
    onPing: () -> Unit,
    onSave: () -> Unit,
    onGoBack: () -> Unit
) {
    val cardBg = if (appDarkTheme()) MirrorCardBgDark else MirrorCardBg
    DarkPurpleBackground {
        Scaffold(
            containerColor = androidx.compose.ui.graphics.Color.Transparent,
            topBar = {
                TopAppBar(
                    title = { Text("API 设置", color = Mirror700, fontWeight = FontWeight.SemiBold) },
                    navigationIcon = {
                        IconButton(onClick = onGoBack) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = Mirror700)
                        }
                    },
                    actions = {
                        IconButton(onClick = onRefresh, enabled = !state.isLoading) {
                            Icon(Icons.Filled.Refresh, "刷新状态", tint = Mirror400)
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = androidx.compose.ui.graphics.Color.Transparent)
                )
            }
        ) { padding ->
            LazyColumn(
                Modifier.fillMaxSize().padding(padding).padding(horizontal = 20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                item {
                    Surface(shape = RoundedCornerShape(16.dp), color = cardBg) {
                        Column(Modifier.padding(16.dp)) {
                            Text("当前供应商", color = Mirror700, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            Text("${state.currentProviderName} · ${state.currentModelName.ifBlank { "未配置模型" }}", fontSize = 14.sp)
                        }
                    }
                }
                item {
                    Surface(shape = RoundedCornerShape(16.dp), color = cardBg) {
                        Column(Modifier.padding(16.dp)) {
                            Text("切换供应商", color = Mirror700, fontWeight = FontWeight.Bold)
                            listOf(
                                "zhipu" to "智谱 GLM",
                                "zhipu_multimodal" to "智谱多模态 GLM-4.6V",
                                "deepseek" to "DeepSeek",
                                "openai" to "GPT-5.5",
                                "custom" to "自定义"
                            ).forEach { (value, label) ->
                                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                    RadioButton(selected = state.selectedProvider == value, onClick = { onProviderChange(value) })
                                    Text(label, modifier = Modifier.weight(1f))
                                    val provider = state.providers.firstOrNull { it.name == value }
                                    Text(provider?.status ?: "", fontSize = 12.sp, color = Mirror400)
                                }
                            }
                        }
                    }
                }
                item {
                    Surface(shape = RoundedCornerShape(16.dp), color = cardBg) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("自定义 API", color = Mirror700, fontWeight = FontWeight.Bold)
                            OutlinedTextField(
                                state.customEndpoint,
                                onEndpointChange,
                                modifier = Modifier.fillMaxWidth(),
                                enabled = !state.isSaving,
                                placeholder = { Text("API 端点地址") },
                                singleLine = true
                            )
                            OutlinedTextField(
                                state.customApiKey,
                                onApiKeyChange,
                                modifier = Modifier.fillMaxWidth(),
                                placeholder = { Text("API 密钥") },
                                enabled = !state.isSaving,
                                singleLine = true,
                                visualTransformation = if (state.showApiKey) VisualTransformation.None else PasswordVisualTransformation(),
                                trailingIcon = {
                                    IconButton(onClick = onToggleApiKey) {
                                        Icon(if (state.showApiKey) Icons.Filled.VisibilityOff else Icons.Filled.Visibility, null)
                                    }
                                }
                            )
                            OutlinedTextField(
                                state.customModel,
                                onModelChange,
                                modifier = Modifier.fillMaxWidth(),
                                enabled = !state.isSaving,
                                placeholder = { Text("模型名称") },
                                singleLine = true
                            )
                        }
                    }
                }
                item {
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                        OutlinedButton(
                            onClick = onPing,
                            enabled = !state.isTesting && !state.isSaving,
                            modifier = Modifier.weight(1f)
                        ) {
                            if (state.isTesting) {
                                CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                            } else {
                                Text("测试连接")
                            }
                        }
                        Button(
                            onClick = onSave,
                            enabled = state.canSave,
                            modifier = Modifier.weight(1f)
                        ) {
                            if (state.isSaving) {
                                CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                            } else {
                                Text("保存")
                            }
                        }
                    }
                }
                item {
                    if (state.chatBusy) {
                        Text("当前回复完成后才能切换 API", color = MaterialTheme.colorScheme.error)
                    }
                    state.message?.let { Text(it, color = Mirror400, modifier = Modifier.padding(vertical = 4.dp)) }
                    state.error?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(vertical = 4.dp)) }
                }
            }
        }
    }
}

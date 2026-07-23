package com.aichat.app.ui.screen

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.data.chat.repository.ChatRepository
import com.aichat.app.data.model.SessionBrief
import com.aichat.app.ui.theme.*
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatHistoryScreen(
    onSessionClick: (Int, Int, String) -> Unit = { _, _, _ -> },
    onGoBack: () -> Unit
) {
    var sessions by remember { mutableStateOf<List<SessionBrief>>(emptyList()) }
    var isLoading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var sessionToDelete by remember { mutableStateOf<SessionBrief?>(null) }
    var showDeleteDialog by remember { mutableStateOf(false) }
    val coroutineScope = rememberCoroutineScope()
    val chatRepository = remember { ChatRepository() }

    fun loadSessions() {
        coroutineScope.launch {
            isLoading = true
            chatRepository.getSessions().fold(
                onSuccess = { sessions = it; isLoading = false },
                onFailure = { error = it.message; isLoading = false }
            )
        }
    }

    LaunchedEffect(Unit) { loadSessions() }

    DarkPurpleBackground {
        Column(Modifier.fillMaxSize()) {
            // Header
            Surface(color = Color.Transparent) {
                Row(Modifier.fillMaxWidth().padding(top = 48.dp).padding(horizontal = 8.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = onGoBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = Mirror700)
                    }
                    Text("聊天记录管理", fontSize = 18.sp, fontWeight = FontWeight.SemiBold,
                        color = Mirror700, modifier = Modifier.weight(1f))
                }
            }

            if (isLoading) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = MirrorPrimary)
                }
            } else if (error != null) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(error!!, color = MirrorError, fontSize = 14.sp)
                        Spacer(Modifier.height(8.dp))
                        TextButton(onClick = { loadSessions() }) { Text("重试") }
                    }
                }
            } else if (sessions.isEmpty()) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Filled.ChatBubble, null, Modifier.size(48.dp), tint = Mirror400)
                        Spacer(Modifier.height(8.dp))
                        Text("暂无聊天记录", color = Mirror400, fontSize = 15.sp)
                    }
                }
            } else {
                LazyColumn(Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(horizontal = 20.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(sessions.sortedByDescending { it.createdAt }, key = { it.id }) { session ->
                        GlassCard(modifier = Modifier.fillMaxWidth().clickable {
                            onSessionClick(session.id, session.personaId, session.personaName.ifBlank { session.title })
                        }, contentPadding = PaddingValues(16.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Box(Modifier.size(44.dp).clip(RoundedCornerShape(12.dp))
                                    .background(MirrorPrimary.copy(alpha = 0.12f)),
                                    contentAlignment = Alignment.Center) {
                                    Icon(Icons.Filled.Chat, null, tint = MirrorPrimary, modifier = Modifier.size(22.dp))
                                }
                                Spacer(Modifier.width(12.dp))
                                Column(Modifier.weight(1f)) {
                                    Text(session.title.ifBlank { "对话记录" },
                                        fontWeight = FontWeight.SemiBold, fontSize = 15.sp,
                                        color = TextMain, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text("${session.messageCount ?: 0} 条消息",
                                        fontSize = 12.sp, color = Mirror400)
                                }
                                IconButton(onClick = {
                                    sessionToDelete = session; showDeleteDialog = true
                                }) {
                                    Icon(Icons.Filled.Delete, null, tint = MirrorError, modifier = Modifier.size(20.dp))
                                }
                            }
                        }
                    }
                    item { Spacer(Modifier.height(16.dp)) }
                }
            }
        }
    }

    // Delete confirmation dialog
    if (showDeleteDialog && sessionToDelete != null) {
        AlertDialog(onDismissRequest = { showDeleteDialog = false; sessionToDelete = null },
            icon = { Icon(Icons.Filled.Warning, null, tint = MirrorError) },
            title = { Text("确认删除") },
            text = { Text("确定要删除与「${sessionToDelete?.title}」的聊天记录吗？\n此操作不可撤销。") },
            containerColor = if (appDarkTheme()) MirrorCardBgDark else MirrorCardBg,
            titleContentColor = if (appDarkTheme()) DarkTextMain else MirrorTextPrimary,
            textContentColor = if (appDarkTheme()) DarkTextMain else MirrorTextPrimary,
            confirmButton = {
                TextButton(onClick = {
                    val s = sessionToDelete
                    if (s != null) {
                        coroutineScope.launch {
                            chatRepository.deleteSession(s.id).fold(
                                onSuccess = { loadSessions() },
                                onFailure = { error = it.message }
                            )
                        }
                    }
                    showDeleteDialog = false; sessionToDelete = null
                }, colors = ButtonDefaults.textButtonColors(contentColor = MirrorError)) { Text("删除") }
            },
            dismissButton = {
                TextButton(onClick = { showDeleteDialog = false; sessionToDelete = null }) { Text("取消", color = MirrorTextPrimary) }
            })
    }
}

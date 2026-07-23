package com.aichat.app.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.data.model.MemoryEvent
import com.aichat.app.ui.theme.*
import com.aichat.app.viewmodel.MemoryManagementUiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MemoryManagementScreen(
    state: MemoryManagementUiState,
    onTypeChange: (String) -> Unit,
    onOpenEditor: () -> Unit,
    onEdit: (MemoryEvent) -> Unit,
    onCloseEditor: () -> Unit,
    onTitleChange: (String) -> Unit,
    onDescriptionChange: (String) -> Unit,
    onEventTypeChange: (String) -> Unit,
    onImportanceChange: (Int) -> Unit,
    onEventTimeChange: (String) -> Unit,
    onSave: () -> Unit,
    onDelete: (MemoryEvent) -> Unit,
    onConfirm: (MemoryEvent) -> Unit,
    onReject: (MemoryEvent) -> Unit,
    onGoBack: () -> Unit
) {
    val filtered = if (state.selectedType == "all") state.events else state.events.filter { it.eventType == state.selectedType }
    val cardBg = if (appDarkTheme()) MirrorCardBgDark else MirrorCardBg
    val snackbarHostState = remember { SnackbarHostState() }
    LaunchedEffect(state.error) {
        state.error?.let { snackbarHostState.showSnackbar(it) }
    }
    DarkPurpleBackground {
        Scaffold(
            containerColor = androidx.compose.ui.graphics.Color.Transparent,
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {
                TopAppBar(
                    title = { Text("${state.personaName} 的记忆", color = Mirror700, fontWeight = FontWeight.SemiBold) },
                    navigationIcon = {
                        IconButton(onClick = onGoBack) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = Mirror700)
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = androidx.compose.ui.graphics.Color.Transparent)
                )
            },
            floatingActionButton = {
                FloatingActionButton(onClick = onOpenEditor, containerColor = Mirror400) {
                    Icon(Icons.Filled.Add, "添加记忆")
                }
            }
        ) { padding ->
            Column(Modifier.fillMaxSize().padding(padding).padding(horizontal = 20.dp)) {
                SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                    val filters = listOf("all" to "全部", "key_event" to "事件", "persona_name" to "姓名", "key_time" to "时间", "user_style" to "风格")
                    filters.forEachIndexed { index, pair ->
                        SegmentedButton(
                            selected = state.selectedType == pair.first,
                            onClick = { onTypeChange(pair.first) },
                            shape = SegmentedButtonDefaults.itemShape(index, filters.size)
                        ) { Text(pair.second) }
                    }
                }
                Spacer(Modifier.height(12.dp))
                if (filtered.isEmpty()) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Text("暂无记忆事件", color = Mirror700)
                    }
                } else {
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        items(filtered, key = { it.id }) { event ->
                            MemoryCard(
                                event = event,
                                cardBg = cardBg,
                                onConfirm = onConfirm,
                                onReject = onReject,
                                onEdit = onEdit,
                                onDelete = onDelete
                            )
                        }
                    }
                }
            }
        }
    }

    if (state.showEditor) {
        AlertDialog(
            onDismissRequest = onCloseEditor,
            containerColor = cardBg,
            titleContentColor = if (appDarkTheme()) DarkTextMain else MirrorTextPrimary,
            textContentColor = if (appDarkTheme()) DarkTextMain else MirrorTextPrimary,
            title = { Text(if (state.editingEventId == null) "新增记忆" else "编辑记忆", color = if (appDarkTheme()) DarkTextMain else MirrorTextPrimary) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(state.title, onTitleChange, label = { Text("标题") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(state.description, onDescriptionChange, label = { Text("描述") }, minLines = 3, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(state.eventTime, onEventTimeChange, label = { Text("提醒时间（如 10分钟、2小时或 ISO 时间）") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("类型", modifier = Modifier.width(48.dp))
                        DropdownEventType(state.eventType, onEventTypeChange)
                    }
                    Text("重要度 ${state.importance}")
                    Slider(
                        value = state.importance.toFloat(),
                        onValueChange = { onImportanceChange(it.toInt()) },
                        valueRange = 1f..5f,
                        steps = 3
                    )
                }
            },
            confirmButton = { TextButton(onClick = onSave, enabled = state.title.isNotBlank() && !state.isSaving) { Text(if (state.isSaving) "保存中" else "保存", color = MirrorPrimary) } },
            dismissButton = { TextButton(onClick = onCloseEditor) { Text("取消", color = MirrorTextPrimary) } }
        )
    }
}

@Composable
private fun DropdownEventType(value: String, onChange: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    Box {
        OutlinedButton(onClick = { expanded = true }) { Text(typeLabel(value)) }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            listOf("key_event" to "关键事件", "persona_name" to "姓名", "key_time" to "关键时间", "user_style" to "表达风格", "custom" to "自定义").forEach { pair ->
                DropdownMenuItem(
                    text = { Text(pair.second) },
                    onClick = { onChange(pair.first); expanded = false }
                )
            }
        }
    }
}

private fun typeLabel(value: String): String = when (value) {
    "persona_name" -> "姓名"
    "key_time" -> "关键时间"
    "user_style" -> "表达风格"
    "custom" -> "自定义"
    else -> "关键事件"
}

@Composable
private fun MemoryCard(
    event: MemoryEvent,
    cardBg: androidx.compose.ui.graphics.Color,
    onConfirm: (MemoryEvent) -> Unit,
    onReject: (MemoryEvent) -> Unit,
    onEdit: (MemoryEvent) -> Unit,
    onDelete: (MemoryEvent) -> Unit
) {
    val isAiGenerated = event.aiGenerated && !event.confirmed
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = cardBg,
        border = if (isAiGenerated)
            androidx.compose.foundation.BorderStroke(1.dp, MirrorPrimary.copy(alpha = 0.4f))
        else null
    ) {
        Column(Modifier.fillMaxWidth().padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            event.title,
                            color = Mirror700,
                            fontWeight = FontWeight.Bold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false)
                        )
                        if (event.aiGenerated) {
                            Spacer(Modifier.width(6.dp))
                            Surface(
                                shape = RoundedCornerShape(4.dp),
                                color = if (event.confirmed) Mirror400.copy(alpha = 0.15f)
                                        else MirrorPrimary.copy(alpha = 0.12f)
                            ) {
                                Text(
                                    if (event.confirmed) "AI 已确认" else "AI 待确认",
                                    fontSize = 10.sp,
                                    maxLines = 1,
                                    softWrap = false,
                                    color = if (event.confirmed) Mirror400 else MirrorPrimary,
                                    modifier = Modifier.padding(horizontal = 4.dp, vertical = 1.dp)
                                )
                            }
                        }
                    }
                    Text(
                        event.description.orEmpty(),
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text("重要度 ${event.importance} · ${typeLabel(event.eventType)}", color = Mirror400)
                }
                Row {
                    IconButton(onClick = { onEdit(event) }) { Icon(Icons.Filled.Edit, "编辑记忆", tint = Mirror400) }
                    IconButton(onClick = { onDelete(event) }) { Icon(Icons.Filled.Delete, "删除记忆", tint = MaterialTheme.colorScheme.error) }
                }
            }
            if (isAiGenerated) {
                Spacer(Modifier.height(8.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = { onReject(event) }) {
                        Text("拒绝", color = MaterialTheme.colorScheme.error)
                    }
                    Spacer(Modifier.width(8.dp))
                    Button(onClick = { onConfirm(event) }) {
                        Text("确认记忆")
                    }
                }
            }
        }
    }
}

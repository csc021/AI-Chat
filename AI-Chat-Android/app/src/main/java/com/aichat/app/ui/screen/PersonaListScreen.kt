package com.aichat.app.ui.screen

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.rememberAsyncImagePainter
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.data.model.Persona
import com.aichat.app.data.model.PresetPersona
import com.aichat.app.ui.theme.*

private val LOCAL_PRESETS = listOf(
    PresetPersona("preset_1", "妈妈", "妈妈", "典型的中国式母亲 — 嘴硬心软，爱唠叨但事事为你操心", listOf("家人", "温暖", "唠叨")),
    PresetPersona("preset_2", "死党", "死党", "损友型好朋友 — 嘴上损你，心里站你，随时可以互骂", listOf("朋友", "损友", "轻松")),
    PresetPersona("preset_3", "前任", "前任", "还在通讯录里的前任 — 熟悉但疏离，偶尔想起偶尔心酸", listOf("前任", "情感", "复杂")),
    PresetPersona("preset_4", "同事", "同事", "关系不错的职场同事 — 可以吐槽老板但不能聊太深", listOf("职场", "同事", "轻松")),
    PresetPersona("preset_5", "恋人", "恋人", "正在交往中的恋人 — 甜腻、黏人、会吃醋但全心全意爱你", listOf("恋人", "甜蜜", "亲密")),
    PresetPersona("preset_6", "朋友", "朋友", "关系不错的普通朋友 — 可以聊天但不过界，有距离但不算远", listOf("朋友", "日常", "轻松")),
    PresetPersona("preset_7", "亲人", "亲人", "家中长辈或平辈亲人 — 血脉相连，无条件的爱与关怀", listOf("亲人", "温暖", "家庭")),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PersonaListScreen(
    personas: List<Persona>, presets: List<PresetPersona>, showPresets: Boolean, creatingPreset: Boolean,
    isLoading: Boolean, error: String? = null, onPersonaClick: (Persona) -> Unit, onDeletePersona: (Persona) -> Unit,
    onUploadClick: () -> Unit, onShowPresets: () -> Unit,
    onCreateFromPreset: (String, String, String, String, PresetPersona) -> Unit,
    onUpdatePersona: (Persona, String, Uri?) -> Unit,
    onProfileClick: () -> Unit, onLogout: () -> Unit
) {
    val dark = appDarkTheme()
    val tc = if (dark) DarkTextMain else TextMain
    val sc = if (dark) DarkTextLight else Mirror400
    val dialogBg = if (dark) MirrorCardBgDark else MirrorCardBg
    val dialogText = if (dark) DarkTextMain else MirrorTextPrimary
    var showFabMenu by remember { mutableStateOf(false) }
    var showPresetPicker by remember { mutableStateOf(false) }
    var showDeleteDialog by remember { mutableStateOf(false) }
    var personaToDelete by remember { mutableStateOf<Persona?>(null) }
    var customizingPreset by remember { mutableStateOf<PresetPersona?>(null) }
    var customName by remember { mutableStateOf("") }
    var customGender by remember { mutableStateOf("") }
    var customPersonality by remember { mutableStateOf("") }
    var customAvatarUri by remember { mutableStateOf<Uri?>(null) }
    var editingPersona by remember { mutableStateOf<Persona?>(null) }
    var editName by remember { mutableStateOf("") }
    var editAvatarUri by remember { mutableStateOf<Uri?>(null) }
    val imagePickerLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let { customAvatarUri = it }
    }
    val editImagePickerLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let { editAvatarUri = it }
    }

    AmbientBackground {
        Scaffold(
            containerColor = Color.Transparent,
            topBar = {
                Surface(color = Color.Transparent) {
                    Row(Modifier.fillMaxWidth().padding(top = 48.dp).padding(horizontal = 20.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Column {
                            Text("AI角色", color = tc, fontWeight = FontWeight.Bold, fontSize = 20.sp)
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text("Mirror", color = sc, fontSize = 12.sp)
                                Spacer(Modifier.width(4.dp))
                                Box(Modifier.size(6.dp).clip(CircleShape).background(OnlineGreen))
                                Text(" AI 在线-随时倾听", color = OnlineGreen, fontSize = 11.sp, fontWeight = FontWeight.Medium)
                            }
                        }
                        Spacer(Modifier.weight(1f))
                        Surface(onClick = { showFabMenu = true },
                            shape = RoundedCornerShape(24.dp),
                            color = MirrorPrimary
                        ) {
                            Row(Modifier.padding(horizontal = 18.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Filled.Add, null, tint = Color.White, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("新建角色", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }
            },
        ) { padding ->
            if (isLoading && personas.isEmpty()) {
                Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = MirrorPrimary)
                }
            } else {
                val grouped = groupPersonasByTime(personas)
                LazyColumn(modifier = Modifier.fillMaxSize().padding(padding),
                    contentPadding = PaddingValues(horizontal = 20.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    if (!error.isNullOrBlank()) {
                        item {
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(14.dp),
                                color = MirrorError.copy(alpha = 0.10f),
                                border = androidx.compose.foundation.BorderStroke(1.dp, MirrorError.copy(alpha = 0.20f))
                            ) {
                                Text(
                                    error,
                                    color = MirrorError,
                                    fontSize = 13.sp,
                                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp)
                                )
                            }
                        }
                    }
                    if (personas.isNotEmpty()) {
                        grouped.forEach { (label, items) ->
                            item {
                                Text(label, color = sc, fontSize = 14.sp, fontWeight = FontWeight.Medium,
                                    modifier = Modifier.padding(top = if (grouped.keys.first() == label) 8.dp else 16.dp, bottom = 4.dp))
                            }
                            items(items, key = { it.id }) { persona ->
                                PersonaGlassCard(persona, dark,
                                    onClick = { onPersonaClick(persona) },
                                    onAvatarClick = {
                                        editingPersona = persona
                                        editName = persona.name
                                        editAvatarUri = null
                                    },
                                    onDelete = { personaToDelete = persona; showDeleteDialog = true })
                            }
                        }
                    }
                    if (personas.isEmpty()) {
                        item {
                            Box(Modifier.fillMaxWidth().padding(vertical = 80.dp), contentAlignment = Alignment.Center) {
                                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                    Icon(Icons.Filled.Person, null, Modifier.size(64.dp), tint = sc)
                                    Spacer(Modifier.height(12.dp))
                                    Text("还没有创建虚拟角色", color = sc, fontSize = 15.sp)
                                    Text("点击右上角「新建角色」开始", color = sc.copy(alpha = 0.6f), fontSize = 12.sp)
                                }
                            }
                        }
                    }
                    item { Spacer(Modifier.height(24.dp)) }
                }
            }
        }
    }

    // FAB Menu Dialog
    if (showFabMenu) {
        AlertDialog(onDismissRequest = { showFabMenu = false },
            containerColor = dialogBg,
            titleContentColor = dialogText,
            textContentColor = dialogText,
            title = { Text("创建角色", fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    Surface(onClick = { showFabMenu = false; onUploadClick() },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp),
                        color = MirrorPrimary.copy(alpha = 0.06f)) {
                        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Filled.UploadFile, null, tint = MirrorPrimary, modifier = Modifier.size(24.dp))
                            Spacer(Modifier.width(12.dp))
                            Column {
                                Text("上传聊天记录", fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                                Text("从 TXT/DOCX 文件中分析人格", color = sc, fontSize = 12.sp)
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Surface(onClick = { showFabMenu = false; showPresetPicker = true },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp),
                        color = MirrorPrimary.copy(alpha = 0.06f)) {
                        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Filled.AutoAwesome, null, tint = MirrorPrimary, modifier = Modifier.size(24.dp))
                            Spacer(Modifier.width(12.dp))
                            Column {
                                Text("使用预设角色", fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                                Text("7 个精选角色可直接使用", color = sc, fontSize = 12.sp)
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showFabMenu = false }) { Text("取消") } })
    }

    // Preset Picker Dialog
    if (showPresetPicker) {
        AlertDialog(onDismissRequest = { showPresetPicker = false },
            containerColor = dialogBg,
            titleContentColor = dialogText,
            textContentColor = dialogText,
            title = { Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.AutoAwesome, null, tint = MirrorPrimary, modifier = Modifier.size(20.dp))
                Text("预设角色", fontWeight = FontWeight.Bold)
            }},
            text = {
                Column(Modifier.heightIn(max = 400.dp).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    LOCAL_PRESETS.forEach { preset ->
                        Surface(onClick = {
                            showPresetPicker = false
                            customizingPreset = preset
                            customName = preset.name
                            customGender = if (isGenderLockedPreset(preset, preset.name)) "" else "女"
                            customPersonality = ""
                            customAvatarUri = null
                        },
                            modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp),
                            color = if (dark) DarkSurface else MirrorCardBg,
                            border = androidx.compose.foundation.BorderStroke(1.dp, if (dark) DarkGlassBorder else Mirror200)) {
                            Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                                Box(Modifier.size(44.dp).clip(RoundedCornerShape(10.dp)).background(MirrorPrimary.copy(alpha = 0.12f)),
                                    contentAlignment = Alignment.Center) {
                                    Text(preset.avatarLabel.take(2), color = MirrorPrimary, fontWeight = FontWeight.Bold, fontSize = 18.sp)
                                }
                                Spacer(Modifier.width(10.dp))
                                Column(Modifier.weight(1f)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Text(preset.name, color = tc, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                        Surface(color = MirrorPrimary.copy(alpha = 0.08f), shape = RoundedCornerShape(4.dp)) {
                                            Text("官方", color = MirrorPrimary, fontSize = 8.sp, modifier = Modifier.padding(horizontal = 4.dp, vertical = 1.dp))
                                        }
                                    }
                                    Text(preset.description, color = sc, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                }
                                Text("选择", color = MirrorPrimary, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showPresetPicker = false }) { Text("关闭") } })
    }

    // Customize Dialog
    if (customizingPreset != null) {
        val preset = customizingPreset
        val genderLocked = preset?.let { isGenderLockedPreset(it, customName) } == true
        LaunchedEffect(genderLocked) {
            if (genderLocked) customGender = ""
        }
        AlertDialog(onDismissRequest = { customizingPreset = null },
            containerColor = dialogBg,
            titleContentColor = dialogText,
            textContentColor = dialogText,
            title = { Text("自定义角色", fontWeight = FontWeight.Bold) },
            text = {
                Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState())) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(64.dp).clip(CircleShape).background(MirrorPrimary.copy(alpha = 0.12f)), contentAlignment = Alignment.Center) {
                            if (customAvatarUri != null) {
                                androidx.compose.foundation.Image(
                                    rememberAsyncImagePainter(model = customAvatarUri), "头像",
                                    Modifier.fillMaxSize().clip(CircleShape), contentScale = ContentScale.Crop)
                            } else {
                                Icon(Icons.Filled.Person, null, tint = MirrorPrimary, modifier = Modifier.size(32.dp))
                            }
                        }
                        Spacer(Modifier.width(20.dp))
                        Column {
                            Surface(onClick = { imagePickerLauncher.launch(arrayOf("image/*")) },
                                color = MirrorPrimary, shape = RoundedCornerShape(10.dp)) {
                                Row(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                                    Icon(Icons.Filled.AddAPhoto, null, tint = Color.White, modifier = Modifier.size(16.dp))
                                    Text("上传头像", color = Color.White, fontSize = 13.sp)
                                }
                            }
                            if (customAvatarUri != null) {
                                TextButton(onClick = { customAvatarUri = null }) {
                                    Text("清除头像", color = MirrorError, fontSize = 12.sp)
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    OutlinedTextField(value = customName, onValueChange = { customName = it },
                        singleLine = true, modifier = Modifier.fillMaxWidth(), label = { Text("角色名称") }, shape = RoundedCornerShape(10.dp))
                    Spacer(Modifier.height(10.dp))
                    if (genderLocked) {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            color = MirrorPrimary.copy(alpha = 0.06f),
                            border = androidx.compose.foundation.BorderStroke(1.dp, MirrorPrimary.copy(alpha = 0.14f))
                        ) {
                            Text(
                                "性别已固定：${fixedGenderLabel(preset, customName)}",
                                color = sc,
                                fontSize = 13.sp,
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp)
                            )
                        }
                    } else {
                        Text("角色性别", color = sc, fontSize = 13.sp)
                        Spacer(Modifier.height(6.dp))
                        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                            listOf("女", "男").forEachIndexed { index, gender ->
                                SegmentedButton(
                                    selected = customGender == gender,
                                    onClick = { customGender = gender },
                                    shape = SegmentedButtonDefaults.itemShape(index = index, count = 2),
                                    label = { Text(if (gender == "女") "女性" else "男性") }
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(
                        value = customPersonality,
                        onValueChange = { customPersonality = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("性格") },
                        placeholder = { Text("温柔、嘴硬心软、毒舌但护短...") },
                        minLines = 2,
                        maxLines = 3,
                        shape = RoundedCornerShape(10.dp)
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    val selectedPreset = customizingPreset
                    if (selectedPreset != null && customName.isNotBlank()) {
                        val gender = if (isGenderLockedPreset(selectedPreset, customName)) "" else customGender.trim()
                        onCreateFromPreset(
                            customName.trim(),
                            customAvatarUri?.toString() ?: "",
                            gender,
                            customPersonality.trim(),
                            selectedPreset
                        )
                    }
                    customizingPreset = null
                    customGender = ""
                    customPersonality = ""
                    customAvatarUri = null
                }, enabled = customName.isNotBlank() && !creatingPreset) {
                    Text(if (creatingPreset) "创建中..." else "创建角色")
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    customizingPreset = null
                    customGender = ""
                    customPersonality = ""
                    customAvatarUri = null
                }) { Text("取消") }
            })
    }

    editingPersona?.let { persona ->
        AlertDialog(onDismissRequest = { editingPersona = null },
            containerColor = dialogBg,
            titleContentColor = dialogText,
            textContentColor = dialogText,
            title = { Text("角色详情", fontWeight = FontWeight.Bold) },
            text = {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.size(70.dp).clip(CircleShape).background(MirrorPrimary.copy(alpha = 0.12f)),
                        contentAlignment = Alignment.Center) {
                        val avatarModel = editAvatarUri ?: resolvePersonaAvatar(persona.avatar.orEmpty()).takeIf { it.isNotBlank() }
                        if (avatarModel != null) {
                            androidx.compose.foundation.Image(
                                rememberAsyncImagePainter(model = avatarModel), "头像",
                                Modifier.fillMaxSize().clip(CircleShape), contentScale = ContentScale.Crop)
                        } else {
                            Icon(Icons.Filled.Person, null, tint = MirrorPrimary, modifier = Modifier.size(34.dp))
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Surface(onClick = { editImagePickerLauncher.launch(arrayOf("image/*")) },
                        color = MirrorPrimary, shape = RoundedCornerShape(10.dp)) {
                        Row(Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Filled.AddAPhoto, null, tint = Color.White, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("上传头像", color = Color.White, fontSize = 13.sp)
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    OutlinedTextField(
                        value = editName,
                        onValueChange = { editName = it },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("角色名称") },
                        shape = RoundedCornerShape(10.dp)
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    onUpdatePersona(persona, editName, editAvatarUri)
                    editingPersona = null
                }, enabled = editName.isNotBlank()) { Text("保存", color = MirrorPrimary) }
            },
            dismissButton = { TextButton(onClick = { editingPersona = null }) { Text("取消") } })
    }

    // Delete Confirm
    if (showDeleteDialog && personaToDelete != null) {
        AlertDialog(onDismissRequest = { showDeleteDialog = false; personaToDelete = null },
            containerColor = dialogBg,
            titleContentColor = dialogText,
            textContentColor = dialogText,
            icon = { Icon(Icons.Filled.Warning, null, tint = MirrorError) },
            title = { Text("确认删除") },
            text = { Text("确定要删除角色「${personaToDelete?.name}」吗？\n关联的所有聊天记录也将被删除。") },
            confirmButton = {
                TextButton(onClick = { personaToDelete?.let { onDeletePersona(it) }; showDeleteDialog = false; personaToDelete = null },
                    colors = ButtonDefaults.textButtonColors(contentColor = MirrorError)) { Text("删除") }
            },
            dismissButton = { TextButton(onClick = { showDeleteDialog = false; personaToDelete = null }) { Text("取消") } })
    }
}

@Composable
private fun PersonaGlassCard(
    persona: Persona,
    dark: Boolean,
    onClick: () -> Unit,
    onAvatarClick: () -> Unit,
    onDelete: () -> Unit
) {
    val tc = if (dark) DarkTextMain else Mirror500
    val sc = if (dark) DarkTextLight else Mist400
    var showDelete by remember(persona.id) { mutableStateOf(false) }
    Box(Modifier.fillMaxWidth().pointerInput(persona.id) {
        detectHorizontalDragGestures { _, dragAmount ->
            if (dragAmount < -8f) showDelete = true
            if (dragAmount > 8f) showDelete = false
        }
    }) {
        Surface(onClick = onClick, modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(24.dp),
            color = if (dark) MirrorCardBgDark else MirrorCardBg,
            border = androidx.compose.foundation.BorderStroke(1.dp, if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.65f))
        ) {
            Row(Modifier.padding(horizontal = 18.dp, vertical = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(52.dp).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.78f)).clickable { onAvatarClick() },
                    contentAlignment = Alignment.Center) {
                    val avatarUrl = resolvePersonaAvatar(persona.avatar.orEmpty())
                    if (avatarUrl.isNotBlank()) {
                        androidx.compose.foundation.Image(
                            rememberAsyncImagePainter(model = avatarUrl), "头像",
                            Modifier.fillMaxSize().clip(RoundedCornerShape(16.dp)), contentScale = ContentScale.Crop)
                    } else {
                        Icon(Icons.Filled.Person, null, tint = MirrorPrimary, modifier = Modifier.size(25.dp))
                    }
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(persona.name, color = tc, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                    val summary = buildPersonaSummary(persona)
                    Text(summary.ifBlank { "开始聊天吧~" }, color = sc, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Icon(Icons.Filled.MoreHoriz, null, tint = sc, modifier = Modifier.size(22.dp))
            }
        }
        if (showDelete) {
            Surface(onClick = onDelete,
                modifier = Modifier.matchParentSize(),
                shape = RoundedCornerShape(24.dp),
                color = MirrorError,
                border = androidx.compose.foundation.BorderStroke(1.dp, MirrorError.copy(alpha = 0.25f))) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.Delete, "删除", tint = Color.White, modifier = Modifier.size(28.dp))
                }
            }
        }
    }
}

private fun resolvePersonaAvatar(avatar: String): String {
    return BackendUrlResolver.resolve(avatar).orEmpty()
}

private fun buildPersonaSummary(persona: Persona): String {
    persona.lastMessage?.let { last ->
        val prefix = if (last.senderType == "user") "你： " else ""
        val mediaLabel = when (last.messageType) {
            "voice" -> "[语音]"
            "image" -> "[图片]"
            "meme" -> "[表情]"
            else -> null
        }
        val body = mediaLabel?.let { "$it ${last.content}".trim() } ?: last.content
        return prefix + body
    }
    val data = persona.personaData ?: return ""
    val list = mutableListOf<String>()
    (data["layer1_identity"] as? Map<*, *>)?.let { id ->
        listOfNotNull(id["occupation_or_role"] as? String, id["relationship_type"] as? String)
            .filter { it.isNotBlank() }.firstOrNull()?.let { list.add(it) }
    }
    (data["layer2_speech_style"] as? Map<*, *>)?.let { sp ->
        (sp["catchphrases"] as? List<*>)?.firstOrNull()?.toString()?.let { list.add(it) }
    }
    if (list.isEmpty()) (data["surface_traits"] as? List<*>)?.firstOrNull()?.toString()?.let { list.add(it) }
    val full = list.joinToString(" · ")
    return if (full.length > 12) full.take(12) + "..." else full
}

private fun isGenderLockedPreset(preset: PresetPersona, name: String): Boolean {
    if (preset.id == "preset_1") return true
    return genderFromRelationName(name.ifBlank { preset.name }) != null
}

private fun fixedGenderLabel(preset: PresetPersona?, name: String): String {
    return when {
        preset?.id == "preset_1" -> "女"
        else -> genderFromRelationName(name.ifBlank { preset?.name.orEmpty() })
    } ?: "由称谓固定"
}

private fun genderFromRelationName(name: String): String? {
    val femaleTerms = listOf("妈妈", "母亲", "妈", "奶奶", "姥姥", "外婆", "姑姑", "阿姨", "姨妈", "姐姐", "妹妹", "女友", "老婆")
    val maleTerms = listOf("爸爸", "父亲", "爸", "爷爷", "姥爷", "外公", "叔叔", "伯伯", "舅舅", "哥哥", "弟弟", "男友", "老公")
    if (femaleTerms.any { name.contains(it) }) return "女"
    if (maleTerms.any { name.contains(it) }) return "男"
    return null
}

private fun groupPersonasByTime(personas: List<Persona>): LinkedHashMap<String, List<Persona>> {
    val result = LinkedHashMap<String, List<Persona>>()
    val today = mutableListOf<Persona>()
    val yesterday = mutableListOf<Persona>()
    val older = mutableListOf<Persona>()

    val now = System.currentTimeMillis()
    val oneDay = 24 * 60 * 60 * 1000L

    for (p in personas) {
        val created = p.createdAt
        if (created == null) { older.add(p); continue }
        try {
            // Simple ISO date parsing
            val parsed = try {
                java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", java.util.Locale.US).parse(created)?.time
            } catch (e: Exception) {
                java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.US).parse(created)?.time
            }
            if (parsed != null) {
                val daysAgo = (now - parsed) / oneDay
                when {
                    daysAgo < 1 -> today.add(p)
                    daysAgo < 2 -> yesterday.add(p)
                    else -> older.add(p)
                }
            } else { older.add(p) }
        } catch (e: Exception) { older.add(p) }
    }

    if (today.isNotEmpty()) result["今天"] = today
    if (yesterday.isNotEmpty()) result["昨天"] = yesterday
    if (older.isNotEmpty()) result["更早"] = older
    return result
}

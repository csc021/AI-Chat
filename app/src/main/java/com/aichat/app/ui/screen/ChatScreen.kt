package com.aichat.app.ui.screen

import android.content.Intent
import android.net.Uri
import android.media.MediaPlayer
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.rememberAsyncImagePainter
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.data.model.ChatMessage
import com.aichat.app.ui.input.ChatInputBar
import com.aichat.app.ui.theme.*
import kotlinx.coroutines.launch
import org.json.JSONObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatScreen(
    personaName: String, personaAvatar: String = "", userAvatar: String = "",
    messages: List<ChatMessage>, inputText: String, isStreaming: Boolean, personaMode: Boolean,
    roleplayMode: Boolean,
    backgroundColor: Int = -1, backgroundImageUri: String = "",
    favoriteMessageKeys: Set<String> = emptySet(), error: String?,
    onInputChange: (String) -> Unit, onPersonaModeChange: (Boolean) -> Unit,
    onRoleplayModeChange: (Boolean) -> Unit,
    onBackgroundColorChange: ((Int) -> Unit)? = null, onBackgroundImageChange: (() -> Unit)? = null,
    onAttachmentClick: (() -> Unit)? = null,
    onVideoAttachmentClick: (() -> Unit)? = null,
    onClearBackground: (() -> Unit)? = null, onToggleFavorite: (ChatMessage) -> Unit = {},
    onMemoryManagementClick: () -> Unit = {},
    onTransferSend: (String, String) -> Unit = { _, _ -> },
    onTransferAccept: (ChatMessage) -> Unit = {},
    onInputAssist: (String) -> Unit = {},
    onVoiceSend: (String) -> Unit = {},
    onSend: () -> Unit, onGoBack: () -> Unit
) {
    val dark = appDarkTheme()
    val listState = rememberLazyListState()
    val coroutineScope = rememberCoroutineScope()
    var showSettings by remember { mutableStateOf(false) }
    var showBgMenu by remember { mutableStateOf(false) }
    val showTypingIndicator = isStreaming && messages.lastOrNull()?.role == "user"
    val lastMessageKey = messages.lastOrNull()?.let {
        "${messages.size}-${it.role}-${it.content.length}-${it.mediaUrl.orEmpty()}"
    } ?: "empty"
    val firstMessage = messages.firstOrNull()
    val conversationKey = "$personaName-${firstMessage?.createdAt.orEmpty()}-${firstMessage?.content?.hashCode() ?: 0}"
    var showNewMessageButton by remember { mutableStateOf(false) }
    var initialScrollDone by remember(conversationKey) { mutableStateOf(false) }
    var observedMessageKey by remember(conversationKey) { mutableStateOf(lastMessageKey) }
    val isNearBottom by remember {
        derivedStateOf {
            val total = listState.layoutInfo.totalItemsCount
            val lastVisible = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            total == 0 || lastVisible >= total - 3
        }
    }

    LaunchedEffect(conversationKey, messages.size, showTypingIndicator) {
        if (messages.isNotEmpty() || showTypingIndicator) {
            val targetIndex = messages.lastIndex + if (showTypingIndicator) 1 else 0
            if (!initialScrollDone) {
                showNewMessageButton = false
                listState.scrollToItem(targetIndex.coerceAtLeast(0))
                observedMessageKey = lastMessageKey
                initialScrollDone = true
            }
        }
    }

    // Follow later messages only when the user is already near the bottom.
    LaunchedEffect(lastMessageKey, showTypingIndicator) {
        if (!initialScrollDone) return@LaunchedEffect
        if (lastMessageKey == observedMessageKey && !showTypingIndicator) return@LaunchedEffect

        if (messages.isNotEmpty() || showTypingIndicator) {
            val targetIndex = messages.lastIndex + if (showTypingIndicator) 1 else 0
            if (isNearBottom) {
                showNewMessageButton = false
                coroutineScope.launch { listState.animateScrollToItem(targetIndex.coerceAtLeast(0)) }
            } else {
                showNewMessageButton = true
            }
            observedMessageKey = lastMessageKey
        }
    }

    val bgColors = listOf(
        Color(0xFFF5F5F5) to "浅灰", Color(0xFFFDF6E3) to "暖白", Color(0xFFE8F4FD) to "淡蓝",
        Color(0xFFF3E5F5) to "淡紫", Color(0xFFE8F5E9) to "淡绿", Color(0xFFFFF3E0) to "暖橙",
        Color(0xFFFCE4EC) to "淡粉", Color(-1) to "默认"
    )
    val hasBgImage = backgroundImageUri.isNotEmpty()
    val actualBg = when {
        hasBgImage -> Color.Transparent
        backgroundColor != -1 -> Color(backgroundColor)
        else -> if (dark) DarkBgStart else Color(0xFFF4ECFF)
    }

    Scaffold(
        containerColor = actualBg,
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(personaName, color = if (dark) DarkTextMain else TextMain, fontSize = 17.sp)
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(6.dp).clip(CircleShape).background(OnlineGreen))
                            Spacer(Modifier.width(4.dp))
                            Text(
                                if (isStreaming) "AI 正在回复…" else "在线 · 刚才活跃",
                                fontSize = 11.sp,
                                color = if (dark) DarkTextLight else Mist400
                            )
                        }
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onGoBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, null,
                            tint = if (dark) DarkTextMain else TextMain)
                    }
                },
                actions = {
                    IconButton(onClick = { showSettings = true }) {
                        Icon(Icons.Filled.Settings, "设置", tint = MirrorPrimary)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        },
        bottomBar = {
            ChatInputBar(
                inputText = inputText,
                isStreaming = isStreaming,
                dark = dark,
                onInputChange = onInputChange,
                onSend = onSend,
                onImageClick = { onAttachmentClick?.invoke() },
                onVideoClick = { onVideoAttachmentClick?.invoke() },
                onTransferSend = onTransferSend,
                onInputAssist = onInputAssist,
                onVoiceRecorded = onVoiceSend
            )
        }
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            if (hasBgImage) {
                Image(rememberAsyncImagePainter(model = backgroundImageUri), "聊天背景",
                    Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            }
            Column(Modifier.fillMaxSize()) {
                if (error != null) {
                    Surface(Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.errorContainer) {
                        Text(error, Modifier.padding(12.dp), color = MaterialTheme.colorScheme.onErrorContainer,
                            style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center)
                    }
                }
                LazyColumn(Modifier.fillMaxSize().weight(1f), state = listState,
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    if (messages.isEmpty()) {
                        item {
                            Box(Modifier.fillMaxWidth().padding(vertical = 64.dp), contentAlignment = Alignment.Center) {
                                Text("开始和 $personaName 聊天吧！", color = if (dark) DarkTextLight else Mirror400)
                            }
                        }
                    }
                    itemsIndexed(
                        messages,
                        key = { index, msg ->
                            "${msg.role}-${msg.createdAt ?: index}-${msg.content.hashCode()}-${msg.mediaUrl.orEmpty()}"
                        }
                    ) { index, msg ->
                        // Show timestamp when time gap > 5 min or first message
                        val showTimestamp = index == 0 || shouldShowTimestamp(
                            messages.getOrNull(index - 1)?.createdAt, msg.createdAt)
                        if (showTimestamp) {
                            TimestampDivider(formatTimestamp(msg.createdAt))
                        }
                        // Replies must render in the next composition. Per-item enter
                        // animations delay and repeatedly restart while streamed content changes.
                        MessageBubble(
                            msg = msg,
                            personaAvatar = personaAvatar,
                            userAvatar = userAvatar,
                            isFavorite = favoriteMessageKeys.contains(favoriteKey(msg)),
                            onToggleFavorite = { onToggleFavorite(msg) },
                            onTransferAccept = { onTransferAccept(msg) }
                        )
                    }
                    if (showTypingIndicator) {
                        item {
                            TypingBubble(personaAvatar = personaAvatar)
                        }
                    }
                }
            }
            AnimatedVisibility(
                visible = showNewMessageButton,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(bottom = 14.dp)
            ) {
                FilledTonalButton(
                    onClick = {
                        showNewMessageButton = false
                        coroutineScope.launch {
                            val targetIndex = messages.lastIndex + if (showTypingIndicator) 1 else 0
                            listState.animateScrollToItem(targetIndex.coerceAtLeast(0))
                        }
                    },
                    colors = ButtonDefaults.filledTonalButtonColors(
                        containerColor = MirrorPrimary,
                        contentColor = Color.White
                    )
                ) {
                    Icon(Icons.Filled.KeyboardArrowDown, null)
                    Spacer(Modifier.width(4.dp))
                    Text("新消息")
                }
            }
        }
    }

    // ═══════ Settings Dialog ═══════
    if (showSettings) {
        AlertDialog(onDismissRequest = { showSettings = false },
            containerColor = if (dark) MirrorCardBgDark else MirrorCardBg,
            titleContentColor = if (dark) DarkTextMain else MirrorTextPrimary,
            textContentColor = if (dark) DarkTextMain else MirrorTextPrimary,
            title = { Text("设置", fontWeight = FontWeight.Bold, color = Mirror700) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    Surface(onClick = { showSettings = false; showBgMenu = true },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp),
                        color = Mirror100.copy(alpha = 0.72f)) {
                        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.7f)),
                                contentAlignment = Alignment.Center) {
                                Icon(Icons.Filled.DarkMode, null, tint = Mirror400, modifier = Modifier.size(24.dp))
                            }
                            Spacer(Modifier.width(14.dp))
                            Column {
                                Text("聊天背景", color = Mirror700, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                                Text("更换颜色或图片", color = Mirror300, fontSize = 12.sp)
                            }
                        }
                    }
                    Surface(onClick = { onPersonaModeChange(!personaMode) },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp),
                        color = Mirror100.copy(alpha = 0.72f)) {
                        Row(Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.7f)),
                                contentAlignment = Alignment.Center) {
                                Icon(Icons.Filled.Favorite, null, tint = Mirror400, modifier = Modifier.size(24.dp))
                            }
                            Spacer(Modifier.width(14.dp))
                            Column(Modifier.weight(1f)) {
                                Text("拟真开关", color = Mirror700, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                                Text("关闭后显示 AI 标识", color = Mirror300, fontSize = 12.sp)
                            }
                            Switch(checked = personaMode, onCheckedChange = { onPersonaModeChange(it) },
                                colors = SwitchDefaults.colors(checkedThumbColor = Color.White, checkedTrackColor = MirrorPrimary))
                        }
                    }
                    Surface(onClick = { onRoleplayModeChange(!roleplayMode) },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp),
                        color = Mirror100.copy(alpha = 0.72f)) {
                        Row(Modifier.padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.7f)),
                                contentAlignment = Alignment.Center) {
                                Icon(Icons.Filled.AutoStories, null, tint = Mirror400, modifier = Modifier.size(24.dp))
                            }
                            Spacer(Modifier.width(14.dp))
                            Column(Modifier.weight(1f)) {
                                Text("剧情模式", color = Mirror700, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                                Text("允许动作、神态和场景描写", color = Mirror300, fontSize = 12.sp)
                            }
                            Switch(checked = roleplayMode, onCheckedChange = { onRoleplayModeChange(it) },
                                colors = SwitchDefaults.colors(checkedThumbColor = Color.White, checkedTrackColor = MirrorPrimary))
                        }
                    }
                    Surface(onClick = { showSettings = false; onMemoryManagementClick() },
                        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp),
                        color = Mirror100.copy(alpha = 0.72f)) {
                        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White.copy(alpha = 0.7f)),
                                contentAlignment = Alignment.Center) {
                                Icon(Icons.Filled.Schedule, null, tint = Mirror400, modifier = Modifier.size(24.dp))
                            }
                            Spacer(Modifier.width(14.dp))
                            Column {
                                Text("记忆管理", color = Mirror700, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                                Text("关键事件、姓名和时间", color = Mirror300, fontSize = 12.sp)
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showSettings = false }) { Text("关闭") } })
    }

    // ═══════ Background Picker Dialog ═══════
    if (showBgMenu && onBackgroundColorChange != null) {
        AlertDialog(onDismissRequest = { showBgMenu = false },
            containerColor = if (dark) MirrorCardBgDark else MirrorCardBg,
            titleContentColor = if (dark) DarkTextMain else MirrorTextPrimary,
            textContentColor = if (dark) DarkTextMain else MirrorTextPrimary,
            title = { Text("更换聊天背景", color = if (dark) DarkTextMain else MirrorTextPrimary) },
            text = {
                Column {
                    Text("选择颜色", style = MaterialTheme.typography.labelMedium)
                    Spacer(Modifier.height(8.dp))
                    bgColors.chunked(4).forEach { row ->
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            row.forEach { (color, name) ->
                                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.weight(1f)) {
                                    Surface(onClick = {
                                        onBackgroundColorChange(if (name == "默认") -1 else color.hashCode())
                                        showBgMenu = false
                                    }, shape = MaterialTheme.shapes.medium, modifier = Modifier.size(40.dp),
                                        color = if (name == "默认") MaterialTheme.colorScheme.surface else color,
                                        border = if (name == "默认") ButtonDefaults.outlinedButtonBorder else null) {}
                                    Text(name, style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(top = 2.dp))
                                }
                            }
                        }
                        Spacer(Modifier.height(6.dp))
                    }
                    Spacer(Modifier.height(16.dp)); HorizontalDivider(); Spacer(Modifier.height(8.dp))
                    TextButton(onClick = {
                        showBgMenu = false
                        onBackgroundImageChange?.invoke()
                    }, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Filled.Image, null)
                        Spacer(Modifier.width(8.dp))
                        Text("从相册选择图片")
                    }
                    if (hasBgImage || backgroundColor != -1) {
                        TextButton(onClick = { onClearBackground?.invoke(); showBgMenu = false },
                            modifier = Modifier.fillMaxWidth()) {
                            Text("恢复默认背景", color = MirrorError)
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showBgMenu = false }) { Text("关闭") } })
    }
}

// ── Helper: Should show timestamp between messages ──
private fun shouldShowTimestamp(prevTime: String?, currentTime: String?): Boolean {
    if (prevTime == null || currentTime == null) return false
    return try {
        val diff = kotlin.math.abs(currentTime.length - prevTime.length) // Simple heuristic
        diff > 5 || prevTime.take(16) != currentTime.take(16) // Different minute level
    } catch (e: Exception) { false }
}

// ── Helper: Format timestamp for display ──
private fun formatTimestamp(createdAt: String?): String {
    if (createdAt == null) return ""
    return try {
        // Extract HH:mm from ISO timestamp or return raw
        if (createdAt.length >= 16) createdAt.substring(11, 16) else createdAt.take(5)
    } catch (e: Exception) { createdAt.take(5) }
}

// ── WeChat-style MessageBubble ──
@Composable
fun MessageBubble(
    msg: ChatMessage,
    personaAvatar: String = "",
    userAvatar: String = "",
    isFavorite: Boolean = false,
    onToggleFavorite: () -> Unit = {},
    onTransferAccept: () -> Unit = {}
) {
    val isUser = msg.role == "user"
    val isMedia = msg.messageType == "image" || msg.messageType == "meme" || msg.messageType == "voice" || msg.messageType == "video"
    val dark = appDarkTheme()
    val avatarUrl = resolveAvatarUrl(if (isUser) userAvatar else personaAvatar)
    val bubbleBg = if (isUser) {
        if (msg.messageType == "transfer" || isMedia) Color.Transparent else Color(0xFF95EC69)
    } else {
        if (msg.messageType == "transfer" || isMedia) Color.Transparent else if (dark) DarkSurface else Color.White
    }
    val textColor = if (dark && !isUser) DarkTextMain else Color(0xFF111111)

    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp),
        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start,
        verticalAlignment = Alignment.Top
    ) {
        if (!isUser) {
            MessageAvatar(avatarUrl, "角色")
            Spacer(Modifier.width(6.dp))
        }
        Column(horizontalAlignment = if (isUser) Alignment.End else Alignment.Start) {
            Box(Modifier.widthIn(max = 280.dp).animateContentSize().clip(RoundedCornerShape(
                topStart = 16.dp, topEnd = 16.dp,
                bottomStart = if (isUser) 16.dp else 4.dp,
                bottomEnd = if (isUser) 4.dp else 16.dp))
                .background(bubbleBg)
                .padding(
                    horizontal = if (msg.messageType == "transfer" || isMedia) 0.dp else 14.dp,
                    vertical = if (msg.messageType == "transfer" || isMedia) 0.dp else 10.dp
                )) {
                if (msg.messageType == "transfer") {
                    TransferMessageCard(
                        content = msg.content,
                        isUser = isUser,
                        hasServerId = msg.id != null,
                        onAccept = onTransferAccept
                    )
                } else {
                    Column {
                        if (msg.messageType == "voice") {
                            VoiceMessageRow(
                                mediaUrl = msg.mediaUrl,
                                isUser = isUser,
                                textColor = textColor
                            )
                        } else if ((msg.messageType == "image" || msg.messageType == "meme") && !msg.mediaUrl.isNullOrBlank()) {
                            ImageMessageContent(
                                mediaUrl = msg.mediaUrl,
                                contentDescription = if (msg.messageType == "meme") "表情包" else "图片消息"
                            )
                            if (msg.content.isNotBlank()) Spacer(Modifier.height(8.dp))
                        } else if (msg.messageType == "video" && !msg.mediaUrl.isNullOrBlank()) {
                            VideoMessageContent(mediaUrl = msg.mediaUrl)
                            if (msg.content.isNotBlank()) Spacer(Modifier.height(8.dp))
                        }
                        if (msg.messageType != "voice" && msg.content.isNotBlank()) {
                            Text(msg.content, style = MaterialTheme.typography.bodyMedium,
                                color = textColor)
                        }
                    }
                }
            }
            IconButton(onClick = onToggleFavorite, modifier = Modifier.size(28.dp)) {
                Icon(
                    Icons.Filled.Star,
                    contentDescription = if (isFavorite) "取消收藏" else "收藏",
                    tint = if (isFavorite) Color(0xFFFFC857) else Mist400.copy(alpha = 0.55f),
                    modifier = Modifier.size(16.dp)
                )
            }
        }
        if (isUser) {
            Spacer(Modifier.width(6.dp))
            MessageAvatar(avatarUrl, "我")
        }
    }
}

@Composable
private fun VideoMessageContent(mediaUrl: String) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val resolvedUrl = remember(mediaUrl) { resolveMediaUrl(mediaUrl) }
    Surface(
        modifier = Modifier
            .width(188.dp)
            .height(112.dp)
            .clip(RoundedCornerShape(6.dp))
            .clickable(enabled = resolvedUrl.isNotBlank()) {
                runCatching {
                    context.startActivity(
                        Intent(Intent.ACTION_VIEW, Uri.parse(resolvedUrl)).apply {
                            setDataAndType(Uri.parse(resolvedUrl), "video/*")
                            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        }
                    )
                }
            },
        color = Color(0xFF202124)
    ) {
        Column(
            modifier = Modifier.fillMaxSize().padding(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Icon(Icons.Filled.PlayCircle, contentDescription = "视频消息", tint = Color.White, modifier = Modifier.size(36.dp))
            Spacer(Modifier.height(6.dp))
            Text("视频", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun ImageMessageContent(
    mediaUrl: String,
    contentDescription: String
) {
    Image(
        painter = rememberAsyncImagePainter(model = resolveMediaUrl(mediaUrl)),
        contentDescription = contentDescription,
        modifier = Modifier
            .width(188.dp)
            .heightIn(min = 112.dp, max = 252.dp)
            .clip(RoundedCornerShape(6.dp)),
        contentScale = ContentScale.Crop
    )
}

@Composable
private fun VoiceMessageRow(
    mediaUrl: String?,
    isUser: Boolean,
    textColor: Color
) {
    val resolvedUrl = remember(mediaUrl) { mediaUrl?.let(::resolveMediaUrl).orEmpty() }
    var playbackState by remember(mediaUrl) { mutableStateOf(VoicePlaybackState.IDLE) }
    var player by remember { mutableStateOf<MediaPlayer?>(null) }
    DisposableEffect(resolvedUrl) {
        onDispose {
            player?.release()
            player = null
        }
    }
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier
            .widthIn(min = 132.dp, max = 210.dp)
            .clip(RoundedCornerShape(6.dp))
            .background(if (isUser) Color(0xFFF0F0F0) else Color(0xFFF7F7F7))
            .padding(horizontal = 12.dp, vertical = 9.dp)
            .clickable(enabled = resolvedUrl.isNotBlank() && playbackState != VoicePlaybackState.LOADING) {
                val current = player
                if (playbackState == VoicePlaybackState.PLAYING && current != null) {
                    current.stop()
                    current.release()
                    player = null
                    playbackState = VoicePlaybackState.IDLE
                    return@clickable
                }
                current?.release()
                player = null
                playbackState = VoicePlaybackState.LOADING
                runCatching {
                    val nextPlayer = MediaPlayer()
                    player = nextPlayer
                    nextPlayer.setDataSource(resolvedUrl)
                    nextPlayer.setOnPreparedListener {
                        if (player === it) {
                            it.start()
                            playbackState = VoicePlaybackState.PLAYING
                        }
                    }
                    nextPlayer.setOnCompletionListener {
                        it.release()
                        if (player === it) player = null
                        playbackState = VoicePlaybackState.IDLE
                    }
                    nextPlayer.setOnErrorListener { failed, _, _ ->
                        failed.release()
                        if (player === failed) player = null
                        playbackState = VoicePlaybackState.ERROR
                        true
                    }
                    nextPlayer.prepareAsync()
                }.onFailure {
                    player?.release()
                    player = null
                    playbackState = VoicePlaybackState.ERROR
                }
            }
    ) {
        if (playbackState == VoicePlaybackState.LOADING) {
            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
        } else {
            Icon(
                if (playbackState == VoicePlaybackState.PLAYING) Icons.Filled.PauseCircle else Icons.Filled.KeyboardVoice,
                contentDescription = "语音消息",
                tint = if (isUser) Color(0xFF111111) else MirrorPrimary,
                modifier = Modifier.size(20.dp)
            )
        }
        Text(
            when (playbackState) {
                VoicePlaybackState.LOADING -> "加载中"
                VoicePlaybackState.PLAYING -> "播放中"
                VoicePlaybackState.ERROR -> "播放失败"
                VoicePlaybackState.IDLE -> "语音消息"
            },
            style = MaterialTheme.typography.bodyMedium,
            color = textColor,
            fontWeight = FontWeight.SemiBold
        )
    }
}

private enum class VoicePlaybackState { IDLE, LOADING, PLAYING, ERROR }

@Composable
private fun TransferMessageCard(
    content: String,
    isUser: Boolean,
    hasServerId: Boolean,
    onAccept: () -> Unit
) {
    val transfer = parseTransferContent(content)
    val statusLabel = when {
        transfer.status == "accepted" -> "已收款"
        transfer.status == "refunded" -> "已退回"
        transfer.status == "expired" -> "已过期"
        else -> if (isUser) {
            "待对方收款"
        } else if (hasServerId) {
            "待收款，点击确认"
        } else {
            "待收款，刷新后确认"
        }
    }
    Surface(
        onClick = {
            if (!isUser && transfer.status == "pending" && hasServerId) onAccept()
        },
        modifier = Modifier.widthIn(min = 172.dp, max = 208.dp),
        shape = RoundedCornerShape(6.dp),
        color = Color(0xFFF5A623),
        shadowElevation = 1.dp
    ) {
        Column {
            Row(
                Modifier.padding(horizontal = 10.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    Modifier
                        .size(34.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(Color.White.copy(alpha = 0.18f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        if (transfer.status == "accepted") Icons.Filled.CheckCircle else Icons.Filled.AccountBalanceWallet,
                        null,
                        tint = Color.White,
                        modifier = Modifier.size(20.dp)
                    )
                }
                Spacer(Modifier.width(8.dp))
                Column(Modifier.weight(1f)) {
                    Text(if (isUser) "转账给 TA" else "TA 转账给你", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    Text("¥${transfer.amount}", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                }
            }
            if (transfer.note.isNotBlank()) {
                Text(
                    transfer.note,
                    color = Color.White.copy(alpha = 0.92f),
                    fontSize = 12.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(horizontal = 10.dp).padding(bottom = 8.dp)
                )
            }
            HorizontalDivider(color = Color.White.copy(alpha = 0.22f), thickness = 0.5.dp)
            Row(
                Modifier
                    .fillMaxWidth()
                    .background(Color(0xFFF9B84A))
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("微信转账", color = Color.White.copy(alpha = 0.86f), fontSize = 11.sp)
                Spacer(Modifier.weight(1f))
                Text(statusLabel, color = Color.White.copy(alpha = 0.92f), fontSize = 11.sp, maxLines = 1)
            }
        }
    }
}

private data class TransferContent(
    val amount: String,
    val note: String,
    val status: String
)

private fun parseTransferContent(content: String): TransferContent {
    return try {
        val json = JSONObject(content)
        TransferContent(
            amount = json.optString("amount", "0.00"),
            note = json.optString("note", ""),
            status = json.optString("status", "pending")
        )
    } catch (_: Exception) {
        TransferContent(amount = "0.00", note = "", status = "pending")
    }
}

@Composable
private fun TypingBubble(personaAvatar: String = "") {
    val dark = appDarkTheme()
    val avatarUrl = resolveAvatarUrl(personaAvatar)
    Row(
        Modifier.fillMaxWidth().padding(vertical = 3.dp),
        horizontalArrangement = Arrangement.Start,
        verticalAlignment = Alignment.Top
    ) {
        MessageAvatar(avatarUrl, "角色")
        Spacer(Modifier.width(6.dp))
        Box(
            Modifier
                .clip(RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp, bottomStart = 4.dp, bottomEnd = 16.dp))
                .background(if (dark) DarkSurface else Color.White)
                .padding(horizontal = 14.dp, vertical = 12.dp)
        ) {
            TypingDots()
        }
    }
}

@Composable
private fun TypingDots() {
    val transition = rememberInfiniteTransition(label = "typing")
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
        repeat(3) { index ->
            val alpha by transition.animateFloat(
                initialValue = 0.25f,
                targetValue = 1f,
                animationSpec = infiniteRepeatable(
                    animation = tween(durationMillis = 520, delayMillis = index * 130),
                    repeatMode = RepeatMode.Reverse
                ),
                label = "dot_$index"
            )
            Box(
                Modifier
                    .size(6.dp)
                    .clip(CircleShape)
                    .background(Mist500.copy(alpha = alpha))
            )
        }
    }
}

private fun favoriteKey(message: ChatMessage): String {
    return "${message.role}|${message.createdAt.orEmpty()}|${message.content.hashCode()}"
}

@Composable
private fun MessageAvatar(avatarUrl: String, desc: String) {
    Box(Modifier.size(34.dp).clip(CircleShape).background(MirrorPrimary.copy(alpha = 0.12f)),
        contentAlignment = Alignment.Center) {
        if (avatarUrl.isNotEmpty()) {
            Image(rememberAsyncImagePainter(model = avatarUrl), desc,
                Modifier.fillMaxSize().clip(CircleShape), contentScale = ContentScale.Crop)
        } else {
            Icon(Icons.Filled.Person, null, Modifier.size(18.dp), tint = MirrorPrimary)
        }
    }
}

private fun resolveAvatarUrl(avatar: String): String {
    return BackendUrlResolver.resolve(avatar).orEmpty()
}

private fun resolveMediaUrl(url: String): String {
    return BackendUrlResolver.resolve(url).orEmpty()
}

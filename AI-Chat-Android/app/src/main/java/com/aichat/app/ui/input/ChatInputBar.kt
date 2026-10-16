package com.aichat.app.ui.input

import android.Manifest
import android.content.pm.PackageManager
import android.media.MediaRecorder
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.EmojiEmotions
import androidx.compose.material.icons.filled.Keyboard
import androidx.compose.material.icons.filled.KeyboardVoice
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.aichat.app.ui.theme.DarkBgMid
import com.aichat.app.ui.theme.DarkGlassBorder
import com.aichat.app.ui.theme.DarkTextLight
import com.aichat.app.ui.theme.DarkTextMain
import com.aichat.app.ui.theme.Mirror100
import com.aichat.app.ui.theme.Mirror200
import com.aichat.app.ui.theme.Mirror300
import com.aichat.app.ui.theme.Mirror400
import com.aichat.app.ui.theme.Mirror50
import com.aichat.app.ui.theme.MirrorPrimary
import com.aichat.app.ui.theme.Mist500
import com.aichat.app.ui.theme.TextMain
import java.io.File

@Composable
fun ChatInputBar(
    inputText: String,
    isStreaming: Boolean,
    dark: Boolean,
    onInputChange: (String) -> Unit,
    onSend: () -> Unit,
    onImageClick: () -> Unit,
    onVideoClick: () -> Unit,
    onTransferSend: (String, String) -> Unit,
    onInputAssist: (String) -> Unit,
    onVoiceRecorded: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var state by remember { mutableStateOf(InputState()) }
    val context = LocalContext.current
    val panelHeight = rememberKeyboardPanelHeight()
    val keyboard = LocalSoftwareKeyboardController.current
    val focusManager = LocalFocusManager.current
    val focusRequester = remember { FocusRequester() }
    val showSend = inputText.isNotBlank()
    var inputFocused by remember { mutableStateOf(false) }
    val inputBorderColor by animateColorAsState(
        targetValue = if (inputFocused) {
            MirrorPrimary.copy(alpha = 0.48f)
        } else {
            Mirror300.copy(alpha = if (dark) 0.34f else 0.56f)
        },
        animationSpec = tween(durationMillis = 160),
        label = "input_border"
    )
    val inputBg = if (dark) DarkBgMid.copy(alpha = 0.52f) else Mirror50.copy(alpha = 0.78f)
    var recorder by remember { mutableStateOf<MediaRecorder?>(null) }
    var recordingFile by remember { mutableStateOf<File?>(null) }
    var recordingStartMs by remember { mutableStateOf(0L) }
    var hasAudioPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
                PackageManager.PERMISSION_GRANTED
        )
    }
    val audioPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        hasAudioPermission = granted
    }

    fun setMode(next: InputMode) {
        state = state.copy(mode = next)
        if (next != InputMode.KEYBOARD) {
            focusManager.clearFocus(force = true)
            keyboard?.hide()
        }
    }

    LaunchedEffect(state.mode) {
        if (state.mode == InputMode.KEYBOARD) {
            focusRequester.requestFocus()
            keyboard?.show()
        }
    }

    fun startVoiceRecording(): Boolean {
        if (!hasAudioPermission) {
            audioPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
            return false
        }
        val file = File(context.cacheDir, "voice_${System.currentTimeMillis()}.m4a")
        return try {
            val nextRecorder = MediaRecorder().apply {
                setAudioSource(MediaRecorder.AudioSource.MIC)
                setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
                setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
                setAudioEncodingBitRate(96_000)
                setAudioSamplingRate(44_100)
                setOutputFile(file.absolutePath)
                prepare()
                start()
            }
            recorder = nextRecorder
            recordingFile = file
            recordingStartMs = System.currentTimeMillis()
            state = state.copy(isRecording = true)
            true
        } catch (_: Exception) {
            runCatching { recorder?.release() }
            recorder = null
            recordingFile = null
            file.delete()
            state = state.copy(isRecording = false)
            false
        }
    }

    fun finishVoiceRecording(send: Boolean) {
        val activeRecorder = recorder
        val file = recordingFile
        recorder = null
        recordingFile = null
        state = state.copy(isRecording = false)
        runCatching {
            activeRecorder?.stop()
        }
        runCatching {
            activeRecorder?.release()
        }
        val durationMs = System.currentTimeMillis() - recordingStartMs
        if (send && file != null && file.exists() && file.length() > 0L && durationMs >= 500L) {
            onVoiceRecorded(file.absolutePath)
        } else {
            file?.delete()
        }
    }

    Column(modifier.fillMaxWidth()) {
        Surface(
            tonalElevation = 3.dp,
            shadowElevation = 3.dp,
            color = if (dark) MaterialTheme.colorScheme.surfaceVariant else Mirror100,
            border = androidx.compose.foundation.BorderStroke(
                1.dp,
                if (dark) DarkGlassBorder else Mirror200.copy(alpha = 0.46f)
            )
        ) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .imePadding()
                    .navigationBarsPadding()
                    .padding(horizontal = 10.dp, vertical = 7.dp),
                verticalAlignment = Alignment.Bottom
            ) {
                IconButton(
                    onClick = { setMode(if (state.mode == InputMode.VOICE) InputMode.KEYBOARD else InputMode.VOICE) },
                    modifier = Modifier.size(42.dp)
                ) {
                    AnimatedContent(
                        targetState = state.mode == InputMode.VOICE,
                        transitionSpec = {
                            (fadeIn(tween(120)) + scaleIn(tween(120), initialScale = 0.86f)) togetherWith
                                (fadeOut(tween(90)) + scaleOut(tween(90), targetScale = 0.86f))
                        },
                        label = "voice_keyboard_icon"
                    ) { voiceMode ->
                        Icon(
                            if (voiceMode) Icons.Filled.Keyboard else Icons.Filled.KeyboardVoice,
                            contentDescription = "语音",
                            tint = MirrorPrimary,
                            modifier = Modifier.size(24.dp)
                        )
                    }
                }
                Spacer(Modifier.width(8.dp))
                if (state.mode == InputMode.VOICE) {
                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .height(42.dp),
                        shape = RoundedCornerShape(22.dp),
                        color = inputBg,
                        border = androidx.compose.foundation.BorderStroke(1.dp, inputBorderColor)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(
                                if (state.isRecording) "正在录音…" else "按住下方圆形按钮说话",
                                color = if (dark) DarkTextMain else TextMain
                            )
                        }
                    }
                } else {
                    BasicTextField(
                        value = inputText,
                        onValueChange = onInputChange,
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 42.dp, max = 110.dp)
                            .animateContentSize(animationSpec = tween(durationMillis = 160))
                            .focusRequester(focusRequester)
                            .onFocusChanged { focusState ->
                                inputFocused = focusState.isFocused
                                if (focusState.isFocused && state.mode != InputMode.KEYBOARD) {
                                    state = state.copy(mode = InputMode.KEYBOARD)
                                }
                            },
                        maxLines = 5,
                        enabled = true,
                        textStyle = TextStyle(
                            color = if (dark) DarkTextMain else TextMain,
                            fontSize = 15.sp,
                            lineHeight = 18.sp
                        ),
                        cursorBrush = SolidColor(MirrorPrimary),
                        decorationBox = { innerTextField ->
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 42.dp, max = 110.dp)
                                    .animateContentSize(animationSpec = tween(durationMillis = 160))
                                    .background(
                                        inputBg,
                                        RoundedCornerShape(22.dp)
                                    )
                                    .border(
                                        1.dp,
                                        inputBorderColor,
                                        RoundedCornerShape(22.dp)
                                    )
                                    .padding(horizontal = 16.dp, vertical = 10.dp),
                                contentAlignment = Alignment.CenterStart
                            ) {
                                if (inputText.isBlank()) {
                                    Text(
                                        "写下你的想法，梦在倾听…",
                                        color = if (dark) DarkTextLight else Mist500,
                                        fontSize = 15.sp,
                                        lineHeight = 18.sp
                                    )
                                }
                                innerTextField()
                            }
                        }
                    )
                }
                Spacer(Modifier.width(6.dp))
                IconButton(
                    onClick = { setMode(if (state.mode == InputMode.EMOJI) InputMode.KEYBOARD else InputMode.EMOJI) },
                    modifier = Modifier.size(42.dp)
                ) {
                    Icon(
                        if (state.mode == InputMode.EMOJI) Icons.Filled.Keyboard else Icons.Filled.EmojiEmotions,
                        "表情",
                        tint = MirrorPrimary,
                        modifier = Modifier.size(24.dp)
                    )
                }
                Spacer(Modifier.width(4.dp))
                IconButton(
                    onClick = { setMode(if (state.mode == InputMode.AI) InputMode.KEYBOARD else InputMode.AI) },
                    modifier = Modifier.size(42.dp)
                ) {
                    Icon(Icons.Filled.AutoAwesome, "AI 输入增强", tint = MirrorPrimary, modifier = Modifier.size(24.dp))
                }
                Spacer(Modifier.width(4.dp))
                AnimatedContent(
                    targetState = showSend,
                    transitionSpec = {
                        (fadeIn(tween(120)) + scaleIn(tween(120), initialScale = 0.86f)) togetherWith
                            (fadeOut(tween(90)) + scaleOut(tween(90), targetScale = 0.86f))
                    },
                    label = "send_or_more"
                ) { hasText ->
                    if (hasText) {
                        IconButton(onClick = onSend, enabled = !isStreaming, modifier = Modifier.size(42.dp)) {
                            Icon(
                                Icons.AutoMirrored.Filled.Send,
                                "发送",
                                tint = if (!isStreaming) MirrorPrimary else Mirror400.copy(alpha = 0.4f),
                                modifier = Modifier.size(24.dp)
                            )
                        }
                    } else {
                        IconButton(
                            onClick = { setMode(if (state.mode == InputMode.MORE) InputMode.KEYBOARD else InputMode.MORE) },
                            modifier = Modifier.size(42.dp)
                        ) {
                            Icon(Icons.Filled.Add, "更多", tint = MirrorPrimary, modifier = Modifier.size(24.dp))
                        }
                    }
                }
            }
        }
        AnimatedVisibility(visible = state.mode in setOf(InputMode.EMOJI, InputMode.MORE, InputMode.VOICE, InputMode.AI)) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(panelHeight)
                    .background(if (dark) MaterialTheme.colorScheme.surface else Mirror100)
            ) {
                when (state.mode) {
                    InputMode.EMOJI -> EmojiPanel(onEmojiClick = { onInputChange(inputText + it) })
                    InputMode.MORE -> MorePanel(
                        onImageClick = onImageClick,
                        onVideoClick = onVideoClick,
                        onTransferClick = { state = state.copy(showTransferDialog = true) }
                    )
                    InputMode.VOICE -> VoicePanel(
                        isRecording = state.isRecording,
                        onPressStart = ::startVoiceRecording,
                        onPressEnd = { send -> finishVoiceRecording(send = send) }
                    )
                    InputMode.AI -> AiAssistPanel(onAssistClick = { action ->
                        onInputAssist(action)
                        setMode(InputMode.KEYBOARD)
                    })
                    else -> Unit
                }
            }
        }
    }

    if (state.showTransferDialog) {
        TransferDialog(
            draft = state.transferDraft,
            onAmountChange = { state = state.copy(transferDraft = state.transferDraft.copy(amount = it)) },
            onNoteChange = { state = state.copy(transferDraft = state.transferDraft.copy(note = it)) },
            onDismiss = { state = state.copy(showTransferDialog = false, transferDraft = TransferDraft()) },
            onConfirm = {
                val amount = parseTransferAmount(state.transferDraft.amount)?.setScale(2)?.toPlainString() ?: return@TransferDialog
                onTransferSend(amount, state.transferDraft.note.trim())
                state = state.copy(showTransferDialog = false, transferDraft = TransferDraft(), mode = InputMode.NONE)
            }
        )
    }
}

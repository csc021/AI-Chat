package com.aichat.app.ui.input

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardVoice
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.aichat.app.ui.theme.MirrorPrimary

@Composable
fun VoicePanel(
    isRecording: Boolean,
    onPressStart: () -> Boolean,
    onPressEnd: (Boolean) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Surface(
            modifier = Modifier.pointerInput(Unit) {
                detectTapGestures(
                    onPress = {
                        if (onPressStart()) {
                            try {
                                tryAwaitRelease()
                            } finally {
                                onPressEnd(true)
                            }
                        }
                    }
                )
            },
            shape = CircleShape,
            color = MirrorPrimary.copy(alpha = if (isRecording) 0.22f else 0.12f)
        ) {
            Icon(
                Icons.Filled.KeyboardVoice,
                contentDescription = "语音",
                tint = MirrorPrimary,
                modifier = Modifier.size(72.dp)
            )
        }
        Text(
            if (isRecording) "松开发送" else "按住说话",
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            fontWeight = FontWeight.SemiBold
        )
    }
}

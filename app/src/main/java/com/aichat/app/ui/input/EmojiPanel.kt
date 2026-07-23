package com.aichat.app.ui.input

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun EmojiPanel(
    onEmojiClick: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val emojis = listOf(
        "😀", "😂", "🤣", "😊", "🥰", "😘", "😎", "😭",
        "😡", "😤", "😳", "🤔", "👍", "🙏", "❤️", "🌹",
        "🎉", "🔥", "💤", "🍵", "☕", "🍰", "🥺", "😏"
    )
    FlowRow(
        modifier = modifier.fillMaxSize().padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        emojis.forEach { emoji ->
            TextButton(onClick = { onEmojiClick(emoji) }) {
                Text(emoji)
            }
        }
    }
}

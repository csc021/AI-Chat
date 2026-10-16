package com.aichat.app.ui.input

import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

@Composable
fun rememberKeyboardPanelHeight(defaultHeight: Dp = 292.dp): Dp {
    val density = LocalDensity.current
    val imeBottom = WindowInsets.ime.getBottom(density)
    return if (imeBottom > 0) {
        with(density) { imeBottom.toDp() }
    } else {
        defaultHeight
    }
}


package com.aichat.app.ui.theme

import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * Full-screen branded backdrop: a soft sky → cream diagonal gradient that
 * echoes the login design language. In dark theme it falls back to a deep
 * navy wash so contrast stays readable.
 *
 * Purely decorative — wraps existing content without altering layout logic.
 */
@Composable
fun BrandBackground(
    modifier: Modifier = Modifier,
    content: @Composable BoxScope.() -> Unit
) {
    val dark = appDarkTheme()
    val brush = if (dark) {
        Brush.verticalGradient(
            listOf(
                InkBackgroundDark,
                InkSurfaceDark,
                Color(0xFF1B2B44)
            )
        )
    } else {
        Brush.linearGradient(
            0f to GradientTop,
            0.55f to GradientMid,
            1f to GradientBottom
        )
    }
    Box(
        modifier = modifier.background(brush),
        content = content
    )
}

/**
 * The "镜" brand mark rendered inside a rounded gold badge with a subtle
 * gradient and soft shadow. Reused across the auth screens.
 */
@Composable
fun BrandLogo(
    modifier: Modifier = Modifier,
    size: Int = 76
) {
    Box(
        modifier = modifier
            .size(size.dp)
            .shadow(12.dp, RoundedCornerShape(percent = 30), clip = false)
            .background(
                brush = Brush.linearGradient(listOf(GoldLight, Gold, GoldDark)),
                shape = RoundedCornerShape(percent = 30)
            ),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = "镜",
            color = Color.White,
            fontWeight = FontWeight.Bold,
            fontSize = (size * 0.5).sp
        )
    }
}

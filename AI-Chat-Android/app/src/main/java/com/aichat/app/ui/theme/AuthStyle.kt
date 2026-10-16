package com.aichat.app.ui.theme

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.TextFieldColors
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp

// ── Light theme tokens ──
private val LightBg = Color(0xFFF2F2F2)
private val LightCard = Color(0xFFFFFFFF)
private val LightTextPrimary = Color(0xFF1A1A2E)
private val LightTextSecondary = Color(0xFF666680)
private val LightAccent = Color(0xFF6C5CE7)
private val LightBorder = Color(0xFFD0D0DD)
private val LightFieldFill = Color(0xFFFFFFFF)

// ── Dark theme tokens ──
private val DarkBg = Color(0xFF12121F)
private val DarkCard = Color(0xFF1E1E32)
private val DarkTextPrimary = Color(0xFFECECF5)
private val DarkTextSecondary = Color(0xFF9999B0)
private val DarkAccent = Color(0xFF8B7CF6)
private val DarkBorder = Color(0xFF3A3A50)
private val DarkFieldFill = Color(0xFF16162A)

// ── Theme-aware color providers ──

@Composable
fun screenBgColor(): Color = if (appDarkTheme()) DarkBg else LightBg

@Composable
fun cardBgColor(): Color = if (appDarkTheme()) DarkCard else LightCard

@Composable
fun textPrimaryColor(): Color = if (appDarkTheme()) DarkTextPrimary else LightTextPrimary

@Composable
fun textSecondaryColor(): Color = if (appDarkTheme()) DarkTextSecondary else LightTextSecondary

@Composable
fun accentColor(): Color = if (appDarkTheme()) DarkAccent else LightAccent

@Composable
fun borderColor(): Color = if (appDarkTheme()) DarkBorder else LightBorder

@Composable
fun fieldFillColor(): Color = if (appDarkTheme()) DarkFieldFill else LightFieldFill

@Composable
fun errorColor(): Color = Color(0xFFE74C3C)

@Composable
fun goldAccentColor(): Color = Color(0xFFEAB308)

@Composable
fun accentAlpha(alpha: Float): Color = accentColor().copy(alpha = alpha)

// ── Legacy compatibility (kept for existing refs) ──
val AuthBgLight = LightBg
val AuthCardBg = LightCard
val AuthTextPrimary = LightTextPrimary
val AuthTextSecondary = LightTextSecondary
val AuthAccent = LightAccent
val AuthAccentGold = Color(0xFFEAB308)
val AuthBorder = LightBorder
val AuthFieldFill = LightFieldFill
val AuthError = Color(0xFFE74C3C)

/** Light gray full-screen backdrop for auth screens. Adapts to dark mode. */
@Composable
fun AuthBackground(
    modifier: Modifier = Modifier,
    content: @Composable BoxScope.() -> Unit
) {
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(screenBgColor()),
        content = content
    )
}

/** Accent-tinted rounded badge for brand icon. */
@Composable
fun AuthBrandMark(
    icon: ImageVector,
    modifier: Modifier = Modifier,
    size: Int = 80
) {
    val accent = accentColor()
    Box(
        modifier = modifier
            .size(size.dp)
            .shadow(
                elevation = 12.dp,
                shape = RoundedCornerShape(24.dp),
                clip = false,
                ambientColor = accent,
                spotColor = accent
            )
            .background(accent.copy(alpha = 0.12f), RoundedCornerShape(24.dp))
            .border(1.dp, accent.copy(alpha = 0.25f), RoundedCornerShape(24.dp)),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = accent,
            modifier = Modifier.size((size * 0.5).dp)
        )
    }
}

/** Light theme input field colors. Adapts to dark mode. */
@Composable
fun authFieldColors(): TextFieldColors {
    val accent = accentColor()
    val border = borderColor()
    val fieldFill = if (appDarkTheme()) DarkFieldFill else LightFieldFill
    val textPrimary = if (appDarkTheme()) DarkTextPrimary else LightTextPrimary
    val textSecondary = if (appDarkTheme()) DarkTextSecondary else LightTextSecondary
    return OutlinedTextFieldDefaults.colors(
        focusedContainerColor = fieldFill,
        unfocusedContainerColor = fieldFill,
        disabledContainerColor = fieldFill,
        errorContainerColor = fieldFill,
        focusedBorderColor = accent,
        unfocusedBorderColor = border,
        disabledBorderColor = border.copy(alpha = 0.5f),
        errorBorderColor = AuthError,
        focusedTextColor = textPrimary,
        unfocusedTextColor = textPrimary,
        disabledTextColor = textSecondary,
        errorTextColor = textPrimary,
        cursorColor = accent,
        focusedPlaceholderColor = textSecondary,
        unfocusedPlaceholderColor = textSecondary
    )
}

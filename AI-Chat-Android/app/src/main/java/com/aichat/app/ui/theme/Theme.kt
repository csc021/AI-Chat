package com.aichat.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

private val LightColorScheme = lightColorScheme(
    primary = Gold,
    onPrimary = OnGold,
    primaryContainer = GoldContainer,
    onPrimaryContainer = OnGoldContainer,

    secondary = SkyBlue,
    onSecondary = OnSkyBlue,
    secondaryContainer = SkyBlueContainer,
    onSecondaryContainer = OnSkyBlueContainer,

    tertiary = Peach,
    onTertiary = OnPeachContainer,
    tertiaryContainer = PeachContainer,
    onTertiaryContainer = OnPeachContainer,

    background = Cream,
    onBackground = Ink,
    surface = SurfaceLight,
    onSurface = Ink,
    surfaceVariant = SurfaceVariantLight,
    onSurfaceVariant = InkMuted,
    outline = Outline,

    error = ErrorRed,
    onError = SurfaceLight
)

private val DarkColorScheme = darkColorScheme(
    primary = GoldLight,
    onPrimary = OnGold,
    primaryContainer = GoldDark,
    onPrimaryContainer = GoldContainer,

    secondary = SkyBlueLight,
    onSecondary = OnSkyBlueContainer,
    secondaryContainer = SkyBlueDark,
    onSecondaryContainer = SkyBlueContainer,

    tertiary = Peach,
    onTertiary = OnPeachContainer,
    tertiaryContainer = OnPeachContainer,
    onTertiaryContainer = PeachContainer,

    background = InkBackgroundDark,
    onBackground = OnDark,
    surface = InkSurfaceDark,
    onSurface = OnDark,
    surfaceVariant = InkSurfaceVariantDark,
    onSurfaceVariant = OnDarkMuted,
    outline = Color(0xFF3C4C60),

    error = Color(0xFFF2938A),
    onError = Color(0xFF3A0906)
)

private val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
    extraLarge = RoundedCornerShape(28.dp)
)

val LocalAppDarkTheme = staticCompositionLocalOf { false }

@Composable
fun appDarkTheme(): Boolean = LocalAppDarkTheme.current

@Composable
fun AIChatAppTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    // Disabled so the "镜" brand palette is always applied instead of the
    // device's Material You colors.
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme

    CompositionLocalProvider(LocalAppDarkTheme provides darkTheme) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = Typography,
            shapes = AppShapes,
            content = content
        )
    }
}

package com.aichat.app.ui.theme

import androidx.compose.ui.graphics.Color

// ─────────────────────────────────────────────────────────────
// Brand palette — global lavender surface with purple actions.
// ─────────────────────────────────────────────────────────────

// Primary — purple
val Gold = Color(0xFF8B5CF6)
val GoldLight = Color(0xFFC4B5FD)
val GoldDark = Color(0xFF6D28D9)
val OnGold = Color(0xFFFFFFFF)
val GoldContainer = Color(0xFFEDE0FF)
val OnGoldContainer = Color(0xFF4C1D95)

// Secondary — lavender
val SkyBlue = Color(0xFF9A5DF0)
val SkyBlueLight = Color(0xFFD8B4FE)
val SkyBlueDark = Color(0xFF7E22CE)
val OnSkyBlue = Color(0xFFFFFFFF)
val SkyBlueContainer = Color(0xFFF1E7FF)
val OnSkyBlueContainer = Color(0xFF4C1D95)

// Tertiary — soft violet accent
val Peach = Color(0xFFB07AFF)
val PeachContainer = Color(0xFFF5EDFF)
val OnPeachContainer = Color(0xFF4C1D95)

// Ink / neutrals
val Ink = Color(0xFF12233B)          // deep navy — primary text
val InkMuted = Color(0xFF5B6B7D)     // secondary text
val Outline = Color(0xFFBBC6D2)

// Surfaces — light theme
val Cream = Color(0xFFF4ECFF)
val SurfaceLight = Color(0xFFF8F2FF)
val SurfaceVariantLight = Color(0xFFEDE0FF)

// Gradient stops used by the branded background wrapper
val GradientTop = Color(0xFFFBF7FF)
val GradientMid = Color(0xFFF4ECFF)
val GradientBottom = Color(0xFFE9DCFF)

// Surfaces — dark theme
val InkBackgroundDark = Color(0xFF0E1826)
val InkSurfaceDark = Color(0xFF16233A)
val InkSurfaceVariantDark = Color(0xFF243448)
val OnDark = Color(0xFFE7EEF6)
val OnDarkMuted = Color(0xFF9FB0C3)

// Status
val ErrorRed = Color(0xFFC5362B)
val SuccessGreen = Color(0xFF3E9E5A)

// ─────────────────────────────────────────────────────────────
// Chat bubbles (names referenced by ChatScreen — kept stable)
// ─────────────────────────────────────────────────────────────
val BubbleUser = Gold
val BubbleAI = Color(0xFFEDF3F9)      // incoming bubble — cool paper
val BackgroundDark = InkBackgroundDark
val SurfaceDark = InkSurfaceDark

// Legacy aliases (retained so any stray references still resolve)
val Purple80 = GoldLight
val PurpleGrey80 = SkyBlueLight
val Pink80 = PeachContainer
val Purple40 = Gold
val PurpleGrey40 = SkyBlue
val Pink40 = Peach

package com.aichat.app.ui.theme

import androidx.compose.animation.core.*
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardArrowRight
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// ═══════════════════════════════════
// 1. Ambient Background (dream-bg + light-orbs)
// ═══════════════════════════════════

@Composable
fun AmbientBackground(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val dark = appDarkTheme()
    val orbAnim = rememberInfiniteTransition(label = "orb")
    val orb1X by orbAnim.animateFloat(0f, 1f, infiniteRepeatable(tween(20000, easing = LinearEasing), RepeatMode.Reverse), "o1x")
    val orb1Y by orbAnim.animateFloat(0f, 1f, infiniteRepeatable(tween(24000, easing = LinearEasing), RepeatMode.Reverse), "o1y")
    val orb2X by orbAnim.animateFloat(1f, 0f, infiniteRepeatable(tween(17000, easing = LinearEasing), RepeatMode.Reverse), "o2x")
    val orb2Y by orbAnim.animateFloat(0f, 1f, infiniteRepeatable(tween(21000, easing = LinearEasing), RepeatMode.Reverse), "o2y")

    Box(modifier = modifier) {
        // Dream gradient
        Box(modifier = Modifier.fillMaxSize().background(
            if (dark) Brush.verticalGradient(listOf(DarkBgStart, DarkBgMid, DarkBgEnd))
            else Brush.verticalGradient(listOf(BgStart, BgMid, BgEnd))
        ))
        // Light orb 1 — top-left
        Box(modifier = Modifier.offset(x = (-20 + orb1X * 30).dp, y = (40 + orb1Y * 20).dp)
            .size(260.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                if (dark) MirrorPrimary.copy(alpha = 0.05f) else MirrorPrimary.copy(alpha = 0.07f),
                Color.Transparent))))
        // Light orb 2 — mid-right
        Box(modifier = Modifier.offset(x = (200 + orb2X * 25).dp, y = (280 + orb2Y * 30).dp)
            .size(220.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                if (dark) Mirror400.copy(alpha = 0.03f) else Mirror400.copy(alpha = 0.06f),
                Color.Transparent))))
        // Light orb 3 — bottom
        Box(modifier = Modifier.offset(x = 60.dp, y = 480.dp).size(180.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                if (dark) Mirror300.copy(alpha = 0.02f) else Mirror300.copy(alpha = 0.05f),
                Color.Transparent))))
        // Glass reflection overlay
        Box(modifier = Modifier.fillMaxSize().background(
            Brush.linearGradient(listOf(Color.White.copy(alpha = 0.10f), Color.Transparent, Color.White.copy(alpha = 0.05f)),
                start = Offset.Zero, end = Offset.Infinite)))
        content()
    }
}

// ═══════════════════════════════════
// 2. Glass Card (CSS: .glass-card)
// ═══════════════════════════════════

@Composable
fun GlassCard(
    modifier: Modifier = Modifier, onClick: (() -> Unit)? = null,
    contentPadding: PaddingValues = PaddingValues(24.dp),
    content: @Composable ColumnScope.() -> Unit
) {
    val dark = appDarkTheme()
    Card(onClick = onClick ?: {},
        modifier = modifier.border(1.dp, if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.35f), RoundedCornerShape(24.dp)),
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = if (dark) DarkCardBg else GlassCardBg),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp)
    ) { Column(modifier = Modifier.padding(contentPadding)) { content() } }
}

// ═══════════════════════════════════
// 3. Brand Button (CSS: .brand-btn + .btn-glow)
// ═══════════════════════════════════

@Composable
fun BrandButton(
    onClick: () -> Unit, text: String, modifier: Modifier = Modifier,
    enabled: Boolean = true, isLoading: Boolean = false, icon: ImageVector? = null, height: Dp = 56.dp
) {
    val grad = if (enabled) listOf(Mirror600, Mirror700, Mirror800) else listOf(Mist400, Mist400, Mist500)
    Button(onClick = onClick, enabled = enabled && !isLoading,
        modifier = modifier.height(height).then(
            if (enabled) Modifier.shadow(12.dp, RoundedCornerShape(28.dp), ambientColor = MirrorPrimary.copy(alpha = 0.3f), spotColor = MirrorPrimary.copy(alpha = 0.25f))
            else Modifier),
        shape = RoundedCornerShape(28.dp),
        colors = ButtonDefaults.buttonColors(containerColor = Color.Transparent, disabledContainerColor = Color.Transparent),
        contentPadding = PaddingValues(0.dp)
    ) {
        Box(Modifier.fillMaxSize().background(Brush.linearGradient(grad, Offset.Zero, Offset.Infinite), RoundedCornerShape(28.dp)),
            contentAlignment = Alignment.Center) {
            if (isLoading) CircularProgressIndicator(Modifier.size(24.dp), color = Color.White, strokeWidth = 2.dp)
            else Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
                if (icon != null) { Icon(icon, null, tint = Color.White, modifier = Modifier.size(20.dp)); Spacer(Modifier.width(8.dp)) }
                Text(text, color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 15.sp, letterSpacing = 1.sp)
            }
        }
    }
}

// ═══════════════════════════════════
// 4. Glass TextField (CSS: .glass-input)
// ═══════════════════════════════════

@Composable
fun GlassTextField(
    value: String, onValueChange: (String) -> Unit, placeholder: String,
    modifier: Modifier = Modifier, leadingIcon: ImageVector? = null,
    trailingIcon: (@Composable () -> Unit)? = null, isPassword: Boolean = false,
    enabled: Boolean = true, singleLine: Boolean = true,
    keyboardType: KeyboardType = KeyboardType.Text, imeAction: ImeAction = ImeAction.Default,
    isError: Boolean = false, height: Dp = 56.dp
) {
    val dark = appDarkTheme()
    val bg = if (dark) DarkSurface else GlassInputBg
    val border = if (dark) DarkGlassBorder else Color.White.copy(alpha = 0.6f)
    val tc = if (dark) DarkTextMain else TextMain
    OutlinedTextField(value, onValueChange, modifier.height(height),
        placeholder = { Text(placeholder, color = Mist400.copy(alpha = 0.6f), fontSize = 14.sp) },
        leadingIcon = if (leadingIcon != null) {
            @Composable { Icon(leadingIcon, null, tint = Mist400, modifier = Modifier.size(18.dp)) }
        } else null,
        trailingIcon = trailingIcon,
        textStyle = TextStyle(color = tc, fontSize = 14.sp, fontWeight = FontWeight.Medium),
        singleLine = singleLine, enabled = enabled, isError = isError,
        visualTransformation = if (isPassword) PasswordVisualTransformation() else VisualTransformation.None,
        keyboardOptions = KeyboardOptions(keyboardType = keyboardType, imeAction = imeAction),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = bg, unfocusedContainerColor = bg,
            disabledContainerColor = bg.copy(alpha = 0.3f), errorContainerColor = bg,
            focusedBorderColor = MirrorPrimary.copy(alpha = 0.3f), unfocusedBorderColor = border,
            disabledBorderColor = border.copy(alpha = 0.3f),
            errorBorderColor = MirrorError.copy(alpha = 0.4f),
            focusedTextColor = tc, unfocusedTextColor = tc, cursorColor = MirrorPrimary,
            focusedPlaceholderColor = Mist400.copy(alpha = 0.6f),
            unfocusedPlaceholderColor = Mist400.copy(alpha = 0.6f)
        ), shape = RoundedCornerShape(28.dp))
}

// ═══════════════════════════════════
// 5. Glass Menu Item (CSS: .menu-item)
// ═══════════════════════════════════

@Composable
fun GlassMenuItem(
    onClick: () -> Unit, icon: ImageVector, label: String,
    modifier: Modifier = Modifier, trailing: (@Composable () -> Unit)? = null, destructive: Boolean = false
) {
    val dark = appDarkTheme()
    val ic = if (destructive) MirrorError else Mirror400
    val tc = if (destructive) MirrorError.copy(alpha = 0.8f)
            else if (dark) DarkTextMain.copy(alpha = 0.9f) else TextMain.copy(alpha = 0.9f)
    Surface(onClick = onClick, modifier = modifier.fillMaxWidth().height(56.dp), shape = RoundedCornerShape(24.dp),
        color = if (dark) DarkCardBg else GlassCardBg,
        border = BorderStroke(1.dp, Color.White.copy(alpha = 0.3f))
    ) {
        Row(Modifier.padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(40.dp).clip(RoundedCornerShape(16.dp)).background(ic.copy(alpha = 0.15f)),
                contentAlignment = Alignment.Center) { Icon(icon, null, tint = ic, modifier = Modifier.size(18.dp)) }
            Spacer(Modifier.width(16.dp))
            Text(label, Modifier.weight(1f), fontSize = 15.sp, fontWeight = FontWeight.Medium, color = tc)
            if (trailing != null) trailing()
            else Icon(Icons.Filled.KeyboardArrowRight, null, tint = ic.copy(alpha = 0.5f), modifier = Modifier.size(20.dp))
        }
    }
}

// ═══════════════════════════════════
// 6. Stat Card (CSS: .stat-card)
// ═══════════════════════════════════

@Composable
fun StatCard(value: String, label: String, modifier: Modifier = Modifier, darkMode: Boolean = false) {
    val dark = darkMode || appDarkTheme()
    Box(modifier.clip(RoundedCornerShape(24.dp)).background(if (dark) DarkCardBg else GlassCardBg)
        .border(1.dp, Color.White.copy(alpha = if (dark) 0.15f else 0.3f), RoundedCornerShape(24.dp)).padding(16.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, fontSize = 24.sp, fontWeight = FontWeight.Bold,
                color = if (dark) DarkTextMain else TextMain)
            Spacer(Modifier.height(4.dp))
            Text(label, fontSize = 12.sp,
                color = if (dark) DarkTextLight.copy(alpha = 0.6f) else Mirror400.copy(alpha = 0.6f),
                fontWeight = FontWeight.Light)
        }
    }
}

// ═══════════════════════════════════
// 7. Timestamp Divider (CSS: .time-stamp)
// ═══════════════════════════════════

@Composable
fun TimestampDivider(text: String, modifier: Modifier = Modifier) {
    val dark = appDarkTheme()
    val lineColor = if (dark) DarkTextLight.copy(alpha = 0.2f) else Mirror300.copy(alpha = 0.4f)
    val textColor = if (dark) DarkTextLight.copy(alpha = 0.5f) else Mist400.copy(alpha = 0.7f)
    Row(modifier = modifier.fillMaxWidth().padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1f).height(1.dp).background(lineColor))
        Text(text, Modifier.padding(horizontal = 12.dp), fontSize = 11.sp, color = textColor, fontWeight = FontWeight.Medium)
        Box(Modifier.weight(1f).height(1.dp).background(lineColor))
    }
}

// ═══════════════════════════════════
// 8. Dark Purple Background (for Profile page)
// ═══════════════════════════════════

@Composable
fun DarkPurpleBackground(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val dark = appDarkTheme()
    val orbAnim = rememberInfiniteTransition(label = "darkOrb")
    val orb1X by orbAnim.animateFloat(0f, 1f, infiniteRepeatable(tween(18000, easing = LinearEasing), RepeatMode.Reverse), "do1x")
    val orb1Y by orbAnim.animateFloat(0f, 1f, infiniteRepeatable(tween(22000, easing = LinearEasing), RepeatMode.Reverse), "do1y")

    Box(modifier = modifier) {
        Box(Modifier.fillMaxSize().background(
            if (dark) {
                Brush.linearGradient(
                    listOf(Color(0xFF1A1035), Color(0xFF0F0F23), Color(0xFF151030), Color(0xFF0F0F23)),
                    start = Offset(0f, 0f),
                    end = Offset(0f, Float.POSITIVE_INFINITY)
                )
            } else {
                Brush.linearGradient(
                    listOf(Color(0xFFFFFFFF), Color(0xFFF8F3FF), Color(0xFFF0E6FF), Color(0xFFFFFFFF)),
                    start = Offset(0f, 0f),
                    end = Offset(0f, Float.POSITIVE_INFINITY)
                )
            }
        ))
        Box(Modifier.offset(x = (200 + orb1X * 30).dp, y = (-50 + orb1Y * 20).dp)
            .size(350.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                MirrorPrimary.copy(alpha = if (dark) 0.08f else 0.10f), Color.Transparent))))
        Box(Modifier.offset(x = -80.dp, y = 400.dp).size(280.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                Mirror400.copy(alpha = if (dark) 0.06f else 0.10f), Color.Transparent))))
        Box(Modifier.offset(x = 150.dp, y = 200.dp).size(200.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                Mirror300.copy(alpha = if (dark) 0.04f else 0.08f), Color.Transparent))))
        Box(Modifier.offset(x = 24.dp, y = 80.dp).size(100.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                Color.White.copy(alpha = 0.22f), Color.Transparent))))
        Box(Modifier.offset(x = 280.dp, y = 300.dp).size(70.dp).clip(CircleShape)
            .background(Brush.radialGradient(listOf(
                Color.White.copy(alpha = 0.18f), Color.Transparent))))
        content()
    }
}

// ═══════════════════════════════════
// 9. Glass Menu Item with pressed state (CSS: .menu-item states)
// ═══════════════════════════════════

enum class MenuItemState { DEFAULT, HOVER, PRESSED }

@Composable
fun GlassMenuItem(
    onClick: () -> Unit, icon: ImageVector, label: String,
    modifier: Modifier = Modifier, trailing: (@Composable () -> Unit)? = null,
    destructive: Boolean = false, itemState: MenuItemState = MenuItemState.DEFAULT
) {
    val dark = appDarkTheme()
    val ic = if (destructive) MirrorError else Mirror400
    val tc = if (destructive) MirrorError.copy(alpha = 0.8f)
            else if (dark) DarkTextMain.copy(alpha = 0.9f) else TextMain.copy(alpha = 0.9f)

    val baseAlpha = when {
        destructive -> 0.10f
        else -> 0.15f
    }
    val bgAlpha = when (itemState) {
        MenuItemState.DEFAULT -> MirrorPrimary.copy(alpha = 0.06f)
        MenuItemState.HOVER -> MirrorPrimary.copy(alpha = 0.12f)
        MenuItemState.PRESSED -> MirrorPrimary.copy(alpha = 0.18f)
    }
    val borderAlpha = when (itemState) {
        MenuItemState.DEFAULT -> Color.White.copy(alpha = 0.3f)
        MenuItemState.HOVER -> Color.White.copy(alpha = 0.45f)
        MenuItemState.PRESSED -> Color.White.copy(alpha = 0.25f)
    }
    val elevation = when (itemState) {
        MenuItemState.HOVER -> 8.dp
        else -> 0.dp
    }

    var pressed by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (pressed || itemState == MenuItemState.PRESSED) 0.98f else 1f,
        animationSpec = tween(200), label = "menuScale")

    Surface(onClick = {
        pressed = true
        onClick()
    }, modifier = modifier.fillMaxWidth().height(56.dp).scale(scale),
        shape = RoundedCornerShape(24.dp),
        color = if (destructive && itemState != MenuItemState.PRESSED) MirrorError.copy(alpha = 0.06f) else bgAlpha,
        border = BorderStroke(1.dp, if (destructive) MirrorError.copy(alpha = 0.15f) else borderAlpha),
        shadowElevation = elevation
    ) {
        Row(Modifier.padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(40.dp).clip(RoundedCornerShape(16.dp))
                .background(if (destructive) MirrorError.copy(alpha = baseAlpha) else ic.copy(alpha = baseAlpha)),
                contentAlignment = Alignment.Center) {
                Icon(icon, null, tint = ic, modifier = Modifier.size(18.dp))
            }
            Spacer(Modifier.width(16.dp))
            Text(label, Modifier.weight(1f), fontSize = 15.sp, fontWeight = FontWeight.Medium, color = tc)
            if (trailing != null) trailing()
            else Icon(Icons.Filled.KeyboardArrowRight, null, tint = ic.copy(alpha = 0.5f), modifier = Modifier.size(20.dp))
        }
    }
    LaunchedEffect(pressed) {
        if (pressed) { kotlinx.coroutines.delay(300); pressed = false }
    }
}

// ═══════════════════════════════════
// 10. Dark Theme Glass Menu Item variant
// ═══════════════════════════════════

@Composable
fun DarkGlassMenuItem(
    onClick: () -> Unit, icon: ImageVector, label: String,
    modifier: Modifier = Modifier, trailing: (@Composable () -> Unit)? = null,
    destructive: Boolean = false, itemState: MenuItemState = MenuItemState.DEFAULT
) {
    val dark = appDarkTheme()
    val ic = when {
        destructive -> MirrorError
        dark -> Color(0xFFA78BFA)
        else -> MirrorPrimary
    }
    val tc = when {
        destructive -> MirrorError
        dark -> Color.White.copy(alpha = 0.9f)
        else -> Mirror700
    }

    val bgColor = when (itemState) {
        MenuItemState.DEFAULT -> if (dark) MirrorPrimary.copy(alpha = 0.08f) else Mirror100.copy(alpha = 0.80f)
        MenuItemState.HOVER -> if (dark) MirrorPrimary.copy(alpha = 0.14f) else Mirror100.copy(alpha = 0.92f)
        MenuItemState.PRESSED -> if (dark) MirrorPrimary.copy(alpha = 0.20f) else Mirror200.copy(alpha = 0.78f)
    }
    val borderColor = when (itemState) {
        MenuItemState.DEFAULT -> Color.White.copy(alpha = if (dark) 0.10f else 0.58f)
        MenuItemState.HOVER -> Color.White.copy(alpha = if (dark) 0.18f else 0.70f)
        MenuItemState.PRESSED -> Color.White.copy(alpha = if (dark) 0.12f else 0.62f)
    }

    var pressed by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (pressed || itemState == MenuItemState.PRESSED) 0.98f else 1f,
        animationSpec = tween(200), label = "darkMenuScale")

    Surface(onClick = {
        pressed = true
        onClick()
    }, modifier = modifier.fillMaxWidth().height(56.dp).scale(scale),
        shape = RoundedCornerShape(24.dp),
        color = if (destructive) MirrorError.copy(alpha = 0.08f) else bgColor,
        border = BorderStroke(1.dp, if (destructive) MirrorError.copy(alpha = 0.15f) else borderColor)
    ) {
        Row(Modifier.padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(40.dp).clip(RoundedCornerShape(16.dp))
                .background(ic.copy(alpha = if (destructive) 0.10f else 0.15f)),
                contentAlignment = Alignment.Center) {
                Icon(icon, null, tint = ic, modifier = Modifier.size(18.dp))
            }
            Spacer(Modifier.width(16.dp))
            Text(label, Modifier.weight(1f), fontSize = 15.sp, fontWeight = FontWeight.Bold, color = tc)
            if (trailing != null) trailing()
            else Icon(Icons.Filled.KeyboardArrowRight, null,
                tint = ic.copy(alpha = 0.4f), modifier = Modifier.size(20.dp))
        }
    }
    LaunchedEffect(pressed) {
        if (pressed) { kotlinx.coroutines.delay(300); pressed = false }
    }
}

// ═══════════════════════════════════
// 11. Dark Theme Stat Card variant
// ═══════════════════════════════════

@Composable
fun DarkStatCard(value: String, label: String, modifier: Modifier = Modifier) {
    val dark = appDarkTheme()
    Box(modifier.clip(RoundedCornerShape(24.dp))
        .background(if (dark) MirrorPrimary.copy(alpha = 0.10f) else Mirror100.copy(alpha = 0.82f))
        .border(1.dp, Color.White.copy(alpha = if (dark) 0.10f else 0.58f), RoundedCornerShape(24.dp))
        .padding(16.dp),
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, fontSize = 22.sp, fontWeight = FontWeight.Bold, color = if (dark) Color.White else Mirror700)
            Spacer(Modifier.height(4.dp))
            Text(label, fontSize = 11.sp,
                color = if (dark) Color.White.copy(alpha = 0.50f) else Mirror300, fontWeight = FontWeight.Medium)
        }
    }
}

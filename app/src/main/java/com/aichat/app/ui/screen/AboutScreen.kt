package com.aichat.app.ui.screen

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.BuildConfig
import com.aichat.app.ui.theme.*

@Composable
fun AboutScreen(onGoBack: () -> Unit) {
    DarkPurpleBackground {
        Column(Modifier.fillMaxSize()) {
            // Header
            Row(Modifier.fillMaxWidth().padding(top = 48.dp).padding(horizontal = 8.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onGoBack) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, null, tint = Mirror700)
                }
                Text("关于「镜」", fontSize = 18.sp, fontWeight = FontWeight.SemiBold,
                    color = Mirror700, modifier = Modifier.weight(1f))
            }

            Column(Modifier.fillMaxSize().padding(horizontal = 32.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center) {

                // Logo
                Box(Modifier.size(80.dp).clip(CircleShape),
                    contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.AutoAwesome, null, Modifier.size(48.dp),
                        tint = Mirror400)
                }
                Spacer(Modifier.height(16.dp))

                Text("镜", fontSize = 36.sp, fontWeight = FontWeight.Light,
                    letterSpacing = 8.sp, color = Mirror700)
                Spacer(Modifier.height(4.dp))
                Text("v${BuildConfig.VERSION_NAME}", fontSize = 14.sp,
                    color = Mirror400, fontWeight = FontWeight.Medium)

                Spacer(Modifier.height(18.dp))

                Text("个人开发者祝你天天开心",
                    fontSize = 14.sp, color = Mirror500,
                    lineHeight = 24.sp, textAlign = TextAlign.Center)

                Spacer(Modifier.height(24.dp))

                Button(onClick = onGoBack,
                    modifier = Modifier.fillMaxWidth().height(52.dp),
                    shape = RoundedCornerShape(26.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = Color.Transparent,
                        disabledContainerColor = Color.Transparent),
                    contentPadding = PaddingValues(0.dp)) {
                    Box(Modifier.fillMaxSize().background(
                        Brush.linearGradient(listOf(Mirror500, Mirror700, Mirror800),
                            start = androidx.compose.ui.geometry.Offset.Zero,
                            end = androidx.compose.ui.geometry.Offset.Infinite),
                        RoundedCornerShape(26.dp)),
                        contentAlignment = Alignment.Center) {
                        Text("返回", color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                    }
                }
            }
        }
    }
}

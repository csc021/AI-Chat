package com.aichat.app.ui.input

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountBalanceWallet
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Videocam
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.aichat.app.ui.theme.Mirror100
import com.aichat.app.ui.theme.MirrorPrimary

@Composable
fun MorePanel(
    onImageClick: () -> Unit,
    onVideoClick: () -> Unit,
    onTransferClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val actions = listOf(
        MoreAction("图片", Icons.Filled.Image, onImageClick),
        MoreAction("视频", Icons.Filled.Videocam, onVideoClick),
        MoreAction("转账", Icons.Filled.AccountBalanceWallet, onTransferClick),
        MoreAction("文件", Icons.Filled.Description, {}),
        MoreAction("位置", Icons.Filled.LocationOn, {}),
        MoreAction("联系人", Icons.Filled.Person, {})
    )
    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        actions.chunked(3).forEach { row ->
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                row.forEach { action ->
                    MoreActionButton(action = action, modifier = Modifier.weight(1f))
                }
                repeat(3 - row.size) {
                    Column(Modifier.weight(1f)) {}
                }
            }
        }
    }
}

private data class MoreAction(
    val label: String,
    val icon: ImageVector,
    val onClick: () -> Unit
)

@Composable
private fun MoreActionButton(action: MoreAction, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier,
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Surface(
            onClick = action.onClick,
            shape = RoundedCornerShape(18.dp),
            color = Mirror100,
            tonalElevation = 0.dp
        ) {
            Icon(
                action.icon,
                contentDescription = action.label,
                tint = MirrorPrimary,
                modifier = Modifier.padding(18.dp).size(26.dp)
            )
        }
        Text(
            action.label,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium
        )
    }
}

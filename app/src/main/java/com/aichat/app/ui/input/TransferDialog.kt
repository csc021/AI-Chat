package com.aichat.app.ui.input

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.aichat.app.ui.theme.MirrorCardBg
import com.aichat.app.ui.theme.MirrorTextPrimary
import com.aichat.app.ui.theme.MirrorPrimary
import java.math.BigDecimal

@Composable
fun TransferDialog(
    draft: TransferDraft,
    onAmountChange: (String) -> Unit,
    onNoteChange: (String) -> Unit,
    onDismiss: () -> Unit,
    onConfirm: () -> Unit
) {
    val validAmount = remember(draft.amount) {
        derivedStateOf { parseTransferAmount(draft.amount) != null }
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = MirrorCardBg,
        titleContentColor = MirrorTextPrimary,
        textContentColor = MirrorTextPrimary,
        title = { Text("模拟转账", fontWeight = FontWeight.Bold) },
        text = {
            Column {
                OutlinedTextField(
                    value = draft.amount,
                    onValueChange = onAmountChange,
                    label = { Text("金额") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    shape = RoundedCornerShape(12.dp)
                )
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(
                    value = draft.note,
                    onValueChange = onNoteChange,
                    label = { Text("备注") },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
            }
        },
        confirmButton = {
            TextButton(onClick = onConfirm, enabled = validAmount.value) {
                Text("发送转账", color = MirrorPrimary)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("取消", color = MirrorTextPrimary) }
        }
    )
}

fun parseTransferAmount(value: String): BigDecimal? {
    val clean = value.trim()
    if (!Regex("""^\d{1,8}(\.\d{1,2})?$""").matches(clean)) return null
    val amount = clean.toBigDecimalOrNull() ?: return null
    return amount.takeIf { it > BigDecimal.ZERO }
}

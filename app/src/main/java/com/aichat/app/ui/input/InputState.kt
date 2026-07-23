package com.aichat.app.ui.input

data class TransferDraft(
    val amount: String = "",
    val note: String = ""
)

data class InputState(
    val mode: InputMode = InputMode.NONE,
    val transferDraft: TransferDraft = TransferDraft(),
    val showTransferDialog: Boolean = false,
    val isRecording: Boolean = false
)


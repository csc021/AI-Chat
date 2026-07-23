package com.aichat.app.domain.chat

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

enum class ChatRequestPhase {
    QUEUED,
    CONNECTING,
    AWAITING_ACK,
    GENERATING,
    HTTP_RECONCILING,
    TERMINAL
}

enum class ChatTimeoutKind { ACK, RESULT }

enum class ChatRecoveryDecision { RECONCILE_THEN_RESEND, RECONCILE_ONLY }

enum class HttpPostFailureDecision { COMPLETE_WITH_POST_ERROR, KEEP_RECONCILING }

data class ChatApiConfigSnapshot(
    val provider: String?,
    val apiKey: String?,
    val apiEndpoint: String?,
    val model: String?
)

data class ActiveChatRequest(
    val clientMessageId: String,
    val personaId: Int,
    val apiConfigSnapshot: ChatApiConfigSnapshot,
    val ackSessionId: Int? = null,
    val ackUserMessageId: Int? = null,
    val requestId: String? = null,
    val receivedChunk: Boolean = false,
    val phase: ChatRequestPhase = ChatRequestPhase.QUEUED
)

sealed interface ChatRequestOutcome {
    data object Sent : ChatRequestOutcome
    data class Failed(val code: String, val message: String) : ChatRequestOutcome
}

data class ChatRequestCompletion(
    val request: ActiveChatRequest,
    val outcome: ChatRequestOutcome
)

/**
 * Owns request correlation and timeout generations. All methods are synchronized so WebSocket,
 * timeout and HTTP reconciliation callbacks can race without producing two terminal outcomes.
 */
class ChatRequestTracker {
    private data class TimerKey(val clientMessageId: String, val kind: ChatTimeoutKind)

    private val requests = linkedMapOf<String, ActiveChatRequest>()
    private val terminalIds = linkedSetOf<String>()
    private val timerTokens = mutableMapOf<TimerKey, Long>()
    private var nextTimerToken = 0L

    @Synchronized
    fun register(request: ActiveChatRequest): Boolean {
        if (request.clientMessageId.isBlank() || request.clientMessageId in terminalIds || requests.containsKey(request.clientMessageId)) {
            return false
        }
        requests[request.clientMessageId] = request
        ChatRequestActivity.onRegistered()
        return true
    }

    @Synchronized
    fun snapshot(clientMessageId: String): ActiveChatRequest? = requests[clientMessageId]

    @Synchronized
    fun transition(clientMessageId: String, phase: ChatRequestPhase): Boolean {
        val current = requests[clientMessageId] ?: return false
        if (current.phase == ChatRequestPhase.TERMINAL) return false
        requests[clientMessageId] = current.copy(phase = phase)
        return true
    }

    @Synchronized
    fun acknowledge(
        clientMessageId: String,
        requestId: String?,
        sessionId: Int?,
        userMessageId: Int?
    ): ActiveChatRequest? {
        if (userMessageId == null || userMessageId <= 0) return null
        val current = requests[clientMessageId] ?: return null
        if (current.phase == ChatRequestPhase.TERMINAL) return null
        val updated = current.copy(
            requestId = requestId ?: current.requestId,
            ackSessionId = sessionId ?: current.ackSessionId,
            ackUserMessageId = userMessageId ?: current.ackUserMessageId,
            phase = ChatRequestPhase.GENERATING
        )
        requests[clientMessageId] = updated
        return updated
    }

    @Synchronized
    fun markChunk(clientMessageId: String): ActiveChatRequest? {
        val current = requests[clientMessageId] ?: return null
        if (current.phase == ChatRequestPhase.TERMINAL) return null
        return current.copy(receivedChunk = true, phase = ChatRequestPhase.GENERATING).also {
            requests[clientMessageId] = it
        }
    }

    @Synchronized
    fun armTimeout(clientMessageId: String, kind: ChatTimeoutKind): Long? {
        if (!requests.containsKey(clientMessageId)) return null
        val token = ++nextTimerToken
        timerTokens[TimerKey(clientMessageId, kind)] = token
        return token
    }

    @Synchronized
    fun cancelTimeout(clientMessageId: String, kind: ChatTimeoutKind): Boolean {
        return timerTokens.remove(TimerKey(clientMessageId, kind)) != null
    }

    @Synchronized
    fun consumeTimeout(clientMessageId: String, kind: ChatTimeoutKind, token: Long): Boolean {
        val key = TimerKey(clientMessageId, kind)
        if (timerTokens[key] != token || !requests.containsKey(clientMessageId)) return false
        timerTokens.remove(key)
        return true
    }

    @Synchronized
    fun complete(clientMessageId: String, outcome: ChatRequestOutcome): ChatRequestCompletion? {
        val current = requests.remove(clientMessageId) ?: return null
        timerTokens.keys.removeAll { it.clientMessageId == clientMessageId }
        terminalIds.add(clientMessageId)
        while (terminalIds.size > MAX_TERMINAL_IDS) terminalIds.remove(terminalIds.first())
        ChatRequestActivity.onCompleted()
        return ChatRequestCompletion(current.copy(phase = ChatRequestPhase.TERMINAL), outcome)
    }

    @Synchronized
    fun isBusy(): Boolean = requests.isNotEmpty()

    companion object {
        private const val MAX_TERMINAL_IDS = 256
    }
}

object ChatRequestActivity {
    private val lock = Any()
    private var count = 0
    private val _isBusy = MutableStateFlow(false)
    val isBusy: StateFlow<Boolean> = _isBusy.asStateFlow()

    internal fun onRegistered() = synchronized(lock) {
        count += 1
        _isBusy.value = count > 0
    }

    internal fun onCompleted() = synchronized(lock) {
        count = (count - 1).coerceAtLeast(0)
        _isBusy.value = count > 0
    }
}

fun recoveryDecision(request: ActiveChatRequest): ChatRecoveryDecision {
    return if (request.ackUserMessageId == null && !request.receivedChunk) {
        ChatRecoveryDecision.RECONCILE_THEN_RESEND
    } else {
        ChatRecoveryDecision.RECONCILE_ONLY
    }
}

fun shouldKeepReconciling(lastKnownStatus: String?): Boolean {
    return lastKnownStatus == null || lastKnownStatus.lowercase() in setOf("queued", "generating")
}

fun httpPostFailureDecision(jobLookupHttpStatus: Int?): HttpPostFailureDecision {
    return if (jobLookupHttpStatus == 404) {
        HttpPostFailureDecision.COMPLETE_WITH_POST_ERROR
    } else {
        HttpPostFailureDecision.KEEP_RECONCILING
    }
}

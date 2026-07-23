package com.aichat.app.viewmodel

import android.app.Application
import androidx.core.graphics.drawable.toBitmap
import android.net.Uri
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.aichat.app.chat.ChatWebSocketClient
import com.aichat.app.chat.ChatWebSocketListener
import com.aichat.app.chat.ChatTransportError
import com.aichat.app.chat.ChatWsEvent
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.chat.WsState
import com.aichat.app.data.chat.local.ChatPreferenceStore
import com.aichat.app.data.chat.repository.ChatRepository
import com.aichat.app.data.local.AppDatabase
import com.aichat.app.data.local.LocalMessageEntity
import com.aichat.app.data.local.LocalSessionEntity
import com.aichat.app.data.model.ChatMessage
import com.aichat.app.data.model.ActiveMessageItem
import com.aichat.app.data.model.InputAssistRequest
import com.aichat.app.data.model.SessionBrief
import com.aichat.app.data.repository.PersonaRepository
import com.aichat.app.data.repository.ApiException
import com.aichat.app.data.repository.TokenManager
import com.aichat.app.data.repository.UserRepository
import com.aichat.app.data.session.SessionManager
import com.aichat.app.domain.chat.model.MessageStatus
import com.aichat.app.domain.chat.ActiveChatRequest
import com.aichat.app.domain.chat.ChatApiConfigSnapshot
import com.aichat.app.domain.chat.ChatRequestOutcome
import com.aichat.app.domain.chat.ChatRequestPhase
import com.aichat.app.domain.chat.ChatRequestTracker
import com.aichat.app.domain.chat.ChatTimeoutKind
import com.aichat.app.domain.chat.ChatRecoveryDecision
import com.aichat.app.domain.chat.HttpPostFailureDecision
import com.aichat.app.domain.chat.httpPostFailureDecision
import com.aichat.app.domain.chat.recoveryDecision
import com.aichat.app.domain.chat.shouldKeepReconciling
import com.aichat.app.domain.chat.usecase.SendMessageUseCase
import com.aichat.app.notification.NotificationHelper
import coil.ImageLoader
import coil.request.ImageRequest
import coil.request.SuccessResult
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import org.json.JSONObject
import java.io.File
import java.util.UUID

data class ChatUiState(
    val personaId: Int = 0,
    val personaName: String = "",
    val personaAvatar: String = "",
    val userAvatar: String = "",
    val currentSessionId: Int? = null,
    val sessions: List<SessionBrief> = emptyList(),
    val messages: List<ChatMessage> = emptyList(),
    val inputText: String = "",
    val isStreaming: Boolean = false,
    val wsState: WsState = WsState.DISCONNECTED,
    val isLoading: Boolean = false,
    val personaMode: Boolean = true,
    val roleplayMode: Boolean = false,
    val backgroundColor: Int = -1,
    val backgroundImageUri: String = "",
    val favoriteMessageKeys: Set<String> = emptySet(),
    val error: String? = null,
    val pendingActiveMessages: List<ActiveMessageItem> = emptyList(),
    val unreadActiveCount: Int = 0
)

class ChatViewModel(application: Application) : AndroidViewModel(application) {
    private val logTag = "SessionChain"

    private val chatRepository = ChatRepository()
    private val personaRepository = PersonaRepository()
    private val userRepository = UserRepository()
    private val tokenManager = TokenManager(application)
    private val chatPreferences = ChatPreferenceStore(application)
    private val chatDao = AppDatabase.get(application).chatDao()
    private val sendMessageUseCase = SendMessageUseCase(chatRepository, chatDao)
    private var streamingJob: Job? = null
    private var heartbeatJob: Job? = null
    private var streamingTimeoutJob: Job? = null
    private var ackTimeoutJob: Job? = null
    private var reconciliationJob: Job? = null
    private var reconciliationOwner: String? = null
    private var isNetworkAvailable = true
    private val wsClient = ChatWebSocketClient.getInstance(viewModelScope) { SessionManager.getAccessTokenSync() }
    private val conversationStates = mutableMapOf<Int, ChatUiState>()
    private var pendingWsMessage: PendingWsMessage? = null
    private val pendingWsQueue = ArrayDeque<PendingWsMessage>()
    private var wsBaseMessages: List<ChatMessage> = emptyList()
    private val wsAssistantContent = StringBuilder()
    private var wsTargetPersonaId: Int = 0
    private var activeWsPersonaId: Int? = null
    private var closingWsPersonaId: Int? = null
    private val requestTracker = ChatRequestTracker()

    private val _uiState = MutableStateFlow(ChatUiState())
    val uiState: StateFlow<ChatUiState> = _uiState.asStateFlow()

    init {
        cleanupStaleSendingMessages()
        registerNetworkCallback()
    }

    private data class PendingWsMessage(
        val clientMessageId: String,
        val content: String,
        val messageType: String,
        val mediaUrl: String?,
        val baseMessages: List<ChatMessage>,
        val personaMode: Boolean,
        val roleplayMode: Boolean,
        val personaId: Int,
        val provider: String?,
        val apiKey: String?,
        val apiEndpoint: String?,
        val model: String?
    )

    private fun updateUi(transform: (ChatUiState) -> ChatUiState) {
        val next = transform(_uiState.value)
        _uiState.value = next
        if (next.personaId > 0) {
            conversationStates[next.personaId] = next
        }
    }

    private fun updateUiForPersona(personaId: Int, transform: (ChatUiState) -> ChatUiState) {
        if (personaId <= 0) return
        val current = _uiState.value
        val source = conversationStates[personaId] ?: current.takeIf { it.personaId == personaId } ?: return
        val next = transform(source)
        conversationStates[personaId] = next
        if (current.personaId == personaId) {
            _uiState.value = next
        }
    }

    private fun saveCurrentConversation() {
        val current = _uiState.value
        if (current.personaId > 0) {
            conversationStates[current.personaId] = current
        }
    }

    private val wsListener = object : ChatWebSocketListener {
        override fun onStateChanged(state: WsState) {
            updateUi { it.copy(wsState = state) }
            if (state == WsState.CONNECTED) startHeartbeat() else stopHeartbeat()
        }

        override fun onEvent(event: ChatWsEvent) {
            when (event) {
                is ChatWsEvent.Connected -> sendPendingWsMessage()
                is ChatWsEvent.SessionCreated -> if (pendingWsMessage == null && event.sessionId > 0) {
                    updateUi { it.copy(currentSessionId = event.sessionId) }
                }
                is ChatWsEvent.MessageAck -> handleMessageAck(event)
                is ChatWsEvent.Chunk -> handleChunk(event)
                is ChatWsEvent.Done -> handleDone(event)
                is ChatWsEvent.Error -> handleServerError(event)
                is ChatWsEvent.TransferUpdated -> handleTransferUpdated(event)
                is ChatWsEvent.ActiveMessage -> handleActiveMessage(event)
                ChatWsEvent.Pong -> Unit
            }
        }

        override fun onTransportError(error: ChatTransportError) {
            val pending = pendingWsMessage
            if (pending == null) {
                updateUi { it.copy(error = error.message) }
                return
            }
            val tracked = requestTracker.snapshot(pending.clientMessageId) ?: return
            reconcileRequest(
                pending = pending,
                allowHttpFallback = recoveryDecision(tracked) == ChatRecoveryDecision.RECONCILE_THEN_RESEND,
                failureMessage = error.message
            )
        }

        override fun onClosed(manual: Boolean) {
            stopHeartbeat()
            if (!manual) {
                val pending = pendingWsMessage ?: return
                val tracked = requestTracker.snapshot(pending.clientMessageId) ?: return
                reconcileRequest(
                    pending,
                    allowHttpFallback = recoveryDecision(tracked) == ChatRecoveryDecision.RECONCILE_THEN_RESEND,
                    failureMessage = "连接已断开，正在同步回复状态"
                )
            }
        }
    }

    private fun pendingFor(clientMessageId: String?): PendingWsMessage? {
        val id = clientMessageId?.takeIf { it.isNotBlank() } ?: return null
        return pendingWsMessage?.takeIf { it.clientMessageId == id }
    }

    private fun handleMessageAck(event: ChatWsEvent.MessageAck) {
        val pending = pendingFor(event.clientMessageId) ?: return
        recordAck(pending, event.requestId, event.sessionId, event.userMessageId)
    }

    private fun recordAck(
        pending: PendingWsMessage,
        requestId: String?,
        sessionId: Int?,
        userMessageId: Int?
    ) {
        val tracked = requestTracker.acknowledge(
            pending.clientMessageId,
            requestId,
            sessionId?.takeIf { it > 0 },
            userMessageId?.takeIf { it > 0 }
        ) ?: return
        cancelAckTimeout(pending.clientMessageId)
        startStreamingTimeout(pending)
        tracked.ackSessionId?.takeIf { it > 0 }?.let { serverSessionId ->
            updateUiForPersona(pending.personaId) { it.copy(currentSessionId = serverSessionId, error = null) }
        }
        viewModelScope.launch {
            sendMessageUseCase.confirmSent(
                pending.clientMessageId,
                tracked.ackUserMessageId,
                tracked.requestId
            )
            tracked.ackSessionId?.takeIf { it > 0 }?.let {
                chatDao.rebindMessageSession(pending.clientMessageId, it)
            }
        }
    }

    private fun handleChunk(event: ChatWsEvent.Chunk) {
        val pending = pendingFor(event.clientMessageId) ?: return
        if (event.userMessageId != null || event.sessionId != null || event.requestId != null) {
            recordAck(pending, event.requestId, event.sessionId, event.userMessageId)
        }
        if (requestTracker.markChunk(pending.clientMessageId) == null || event.delta.isBlank()) return
        startStreamingTimeout(pending)
        wsAssistantContent.append(event.delta)
        updateUiForPersona(pending.personaId) {
            it.copy(
                messages = pending.baseMessages + ChatMessage(
                    role = "assistant",
                    content = wsAssistantContent.toString()
                ),
                isStreaming = true,
                error = null
            )
        }
    }

    private fun handleDone(event: ChatWsEvent.Done) {
        val pending = pendingFor(event.clientMessageId) ?: return
        recordAck(pending, event.requestId, event.sessionId, event.userMessageId)
        completeSuccess(
            pending = pending,
            requestId = event.requestId,
            sessionId = event.sessionId,
            userMessageId = event.userMessageId,
            messageId = event.messageId,
            content = event.content ?: wsAssistantContent.toString(),
            messageType = event.messageType,
            mediaUrl = event.mediaUrl,
            createdAt = null
        )
    }

    private fun handleServerError(event: ChatWsEvent.Error) {
        val pending = pendingFor(event.clientMessageId) ?: return
        recordAck(pending, event.requestId, event.sessionId, event.userMessageId)
        completeFailure(pending, event.code, event.message)
    }

    private fun handleTransferUpdated(event: ChatWsEvent.TransferUpdated) {
        if (event.messageId <= 0 || event.content.isBlank()) return
        viewModelScope.launch {
            chatDao.updateMessageContentByServerId(event.messageId, event.content)
            updateUi { state ->
                state.copy(
                    messages = state.messages.map { message ->
                        if (message.id == event.messageId) message.copy(content = event.content) else message
                    }
                )
            }
        }
    }

    private fun handleActiveMessage(event: ChatWsEvent.ActiveMessage) {
        if (event.personaId <= 0 || event.content.isBlank()) return
        val item = ActiveMessageItem(
            id = event.messageId,
            personaId = event.personaId,
            content = event.content,
            triggerType = event.triggerType,
            createdAt = ""
        )
        updateUiForPersona(event.personaId) { state ->
            val exists = state.pendingActiveMessages.any { message -> message.id == event.messageId }
            val pendingMessages = if (exists) state.pendingActiveMessages else state.pendingActiveMessages + item
            val isCurrentSession = event.sessionId != null && event.sessionId == state.currentSessionId
            val alreadyVisible = event.chatMessageId != null && state.messages.any { it.id == event.chatMessageId }
            val messages = if (isCurrentSession && !alreadyVisible) {
                state.messages + ChatMessage(
                    id = event.chatMessageId,
                    role = "assistant",
                    content = event.content
                )
            } else {
                state.messages
            }
            state.copy(
                messages = messages,
                pendingActiveMessages = pendingMessages,
                unreadActiveCount = pendingMessages.size
            )
        }
        val sessionId = event.sessionId ?: return
        val chatMessageId = event.chatMessageId ?: return
        viewModelScope.launch {
            chatDao.upsertMessage(
                LocalMessageEntity(
                    serverId = chatMessageId,
                    sessionId = sessionId,
                    role = "ai",
                    content = event.content,
                    status = MessageStatus.SENT.name.lowercase()
                )
            )
        }
    }

    private fun completeSuccess(
        pending: PendingWsMessage,
        requestId: String?,
        sessionId: Int?,
        userMessageId: Int?,
        messageId: Int?,
        content: String,
        messageType: String,
        mediaUrl: String?,
        createdAt: String?
    ) {
        if (pendingWsMessage?.clientMessageId != pending.clientMessageId) return
        if (requestId != null || sessionId != null || userMessageId != null) {
            requestTracker.acknowledge(pending.clientMessageId, requestId, sessionId, userMessageId)
        }
        val completion = requestTracker.complete(pending.clientMessageId, ChatRequestOutcome.Sent) ?: return
        val targetSessionId = sessionId?.takeIf { it > 0 }
            ?: completion.request.ackSessionId
            ?: (conversationStates[pending.personaId] ?: _uiState.value).currentSessionId
        val finalMessage = ChatMessage(
            id = messageId,
            role = "assistant",
            content = content,
            createdAt = createdAt,
            messageType = messageType,
            mediaUrl = mediaUrl
        )
        viewModelScope.launch {
            sendMessageUseCase.confirmSent(
                pending.clientMessageId,
                userMessageId ?: completion.request.ackUserMessageId,
                requestId ?: completion.request.requestId
            )
            sendMessageUseCase.markReplySent(pending.clientMessageId)
            if (targetSessionId != null && (content.isNotBlank() || !mediaUrl.isNullOrBlank())) {
                chatDao.upsertReply(
                    pending.clientMessageId,
                    LocalMessageEntity(
                        serverId = messageId,
                        sessionId = targetSessionId,
                        requestId = requestId ?: completion.request.requestId,
                        role = "assistant",
                        content = content,
                        messageType = messageType,
                        mediaUrl = mediaUrl,
                        status = MessageStatus.SENT.name.lowercase(),
                        createdAt = createdAt
                    )
                )
            }
        }
        updateUiForPersona(pending.personaId) { state ->
            state.copy(
                currentSessionId = targetSessionId ?: state.currentSessionId,
                messages = if (content.isNotBlank() || !mediaUrl.isNullOrBlank()) {
                    pending.baseMessages + finalMessage
                } else {
                    pending.baseMessages
                },
                isStreaming = false,
                error = null
            )
        }
        Log.d(logTag, "chat terminal sent clientMessageId=${pending.clientMessageId} messageId=$messageId")
        clearCompletedRequest(pending.clientMessageId)
    }

    private fun completeFailure(pending: PendingWsMessage, code: String, message: String) {
        if (pendingWsMessage?.clientMessageId != pending.clientMessageId) return
        val completion = requestTracker.complete(
            pending.clientMessageId,
            ChatRequestOutcome.Failed(code, message)
        ) ?: return
        viewModelScope.launch {
            if (completion.request.ackUserMessageId == null) {
                sendMessageUseCase.markDeliveryFailed(pending.clientMessageId, code, message)
            } else {
                sendMessageUseCase.confirmSent(
                    pending.clientMessageId,
                    completion.request.ackUserMessageId,
                    completion.request.requestId
                )
            }
            sendMessageUseCase.markReplyFailed(pending.clientMessageId, code, message)
        }
        updateUiForPersona(pending.personaId) {
            it.copy(messages = pending.baseMessages, isStreaming = false, error = message)
        }
        Log.d(logTag, "chat terminal failed clientMessageId=${pending.clientMessageId} code=$code")
        clearCompletedRequest(pending.clientMessageId)
    }

    private fun clearCompletedRequest(clientMessageId: String) {
        cancelRequestTimeouts(clientMessageId)
        ackTimeoutJob?.cancel()
        ackTimeoutJob = null
        streamingTimeoutJob?.cancel()
        streamingTimeoutJob = null
        if (reconciliationOwner == clientMessageId) {
            reconciliationJob?.cancel()
            reconciliationJob = null
            reconciliationOwner = null
        }
        if (pendingWsMessage?.clientMessageId != clientMessageId) return
        pendingWsMessage = null
        activeWsPersonaId = null
        wsTargetPersonaId = 0
        wsAssistantContent.clear()
        wsBaseMessages = emptyList()
        loadSessions()
        sendNextQueuedMessage()
    }

    private fun registerNetworkCallback() {
        val cm = getApplication<Application>()
            .getSystemService(Application.CONNECTIVITY_SERVICE) as ConnectivityManager
        val request = NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()
        cm.registerNetworkCallback(request, object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                isNetworkAvailable = true
                // 网络恢复 → 重试未完成的流
                if (_uiState.value.isStreaming && pendingWsMessage != null) {
                    connectWebSocket()
                } else if (_uiState.value.isStreaming && _uiState.value.currentSessionId != null) {
                    retryPendingStream()
                }
            }
            override fun onLost(network: Network) {
                isNetworkAvailable = false
            }
        })
    }

    private fun startHeartbeat() {
        if (heartbeatJob?.isActive == true) return
        heartbeatJob = viewModelScope.launch {
            while (true) {
                delay(30_000)
                wsClient.sendPing()
            }
        }
    }

    private fun stopHeartbeat() {
        heartbeatJob?.cancel()
        heartbeatJob = null
    }

    private fun connectWebSocket() {
        if (!SessionManager.isRestored()) {
            SessionManager.initialize(getApplication())
            SessionManager.restore()
        }
        val pending = pendingWsMessage
        val sessionId = pending?.let {
            (conversationStates[it.personaId] ?: _uiState.value).currentSessionId
        } ?: _uiState.value.currentSessionId
        wsClient.connect(sessionId ?: 0, wsListener)
    }

    private fun sendPendingWsMessage() {
        val pending = pendingWsMessage ?: return
        val tracked = requestTracker.snapshot(pending.clientMessageId) ?: return
        if (tracked.phase != ChatRequestPhase.QUEUED && tracked.phase != ChatRequestPhase.CONNECTING) return
        activeWsPersonaId = pending.personaId
        wsTargetPersonaId = pending.personaId
        wsBaseMessages = pending.baseMessages
        wsAssistantContent.clear()
        requestTracker.transition(pending.clientMessageId, ChatRequestPhase.AWAITING_ACK)
        startAckTimeout(pending)
        Log.d(
            logTag,
            "chat ws send clientMessageId=${pending.clientMessageId} personaId=${pending.personaId} state=${wsClient.currentState()}"
        )
        val sent = wsClient.sendMessage(
            clientMessageId = pending.clientMessageId,
            content = pending.content,
            personaMode = pending.personaMode,
            roleplayMode = pending.roleplayMode,
            personaId = pending.personaId,
            sessionId = (conversationStates[pending.personaId] ?: _uiState.value).currentSessionId,
            messageType = pending.messageType,
            mediaUrl = pending.mediaUrl,
            provider = pending.provider,
            apiKey = pending.apiKey,
            apiEndpoint = pending.apiEndpoint,
            model = pending.model
        )
        if (!sent) {
            cancelAckTimeout(pending.clientMessageId)
            reconcileRequest(pending, allowHttpFallback = true, failureMessage = "WebSocket 暂不可用")
        }
    }

    private fun queueWsMessage(pending: PendingWsMessage) {
        val registered = requestTracker.register(
            ActiveChatRequest(
                clientMessageId = pending.clientMessageId,
                personaId = pending.personaId,
                apiConfigSnapshot = ChatApiConfigSnapshot(
                    provider = pending.provider,
                    apiKey = pending.apiKey,
                    apiEndpoint = pending.apiEndpoint,
                    model = pending.model
                )
            )
        )
        if (!registered) return
        if (pendingWsMessage == null && activeWsPersonaId == null) {
            pendingWsMessage = pending
            sendOrConnectPendingMessage()
        } else {
            pendingWsQueue.addLast(pending)
        }
    }

    private fun sendNextQueuedMessage() {
        if (pendingWsMessage != null || activeWsPersonaId != null) return
        val next = pendingWsQueue.removeFirstOrNull() ?: return
        pendingWsMessage = next
        sendOrConnectPendingMessage()
    }

    private fun sendOrConnectPendingMessage() {
        pendingWsMessage?.let { requestTracker.transition(it.clientMessageId, ChatRequestPhase.CONNECTING) }
        connectWebSocket()
    }

    private fun reconcileRequest(
        pending: PendingWsMessage,
        allowHttpFallback: Boolean,
        failureMessage: String
    ) {
        if (pendingWsMessage?.clientMessageId != pending.clientMessageId) return
        if (reconciliationOwner == pending.clientMessageId && reconciliationJob?.isActive == true) return
        requestTracker.transition(pending.clientMessageId, ChatRequestPhase.HTTP_RECONCILING)
        reconciliationOwner = pending.clientMessageId
        reconciliationJob = viewModelScope.launch {
            val initial = chatRepository.getChatJob(pending.clientMessageId)
            val job = initial.getOrNull()
            when {
                job != null -> {
                    if (!applyChatJob(pending, job)) pollChatJob(pending, failureMessage)
                }
                allowHttpFallback -> sendHttpFallback(pending, failureMessage)
                else -> pollChatJob(pending, failureMessage)
            }
        }
    }

    private suspend fun sendHttpFallback(pending: PendingWsMessage, failureMessage: String) {
        val tracked = requestTracker.snapshot(pending.clientMessageId) ?: return
        if (tracked.ackUserMessageId != null || tracked.receivedChunk) {
            pollChatJob(pending, failureMessage)
            return
        }
        val state = conversationStates[pending.personaId] ?: _uiState.value
        val sendResult = chatRepository.sendMessage(
            personaId = pending.personaId,
            message = pending.content,
            sessionId = state.currentSessionId,
            clientMessageId = pending.clientMessageId,
            personaMode = pending.personaMode,
            roleplayMode = pending.roleplayMode,
            apiKey = pending.apiKey,
            provider = pending.provider,
            apiEndpoint = pending.apiEndpoint,
            model = pending.model,
            messageType = pending.messageType,
            mediaUrl = pending.mediaUrl
        )
        val queued = sendResult.getOrNull()
        if (queued == null) {
            val postError = sendResult.exceptionOrNull()
            val reconciliation = chatRepository.getChatJob(pending.clientMessageId)
            val durableJob = reconciliation.getOrNull()
            if (durableJob != null) {
                if (!applyChatJob(pending, durableJob)) pollChatJob(pending, failureMessage)
                return
            }
            val lookupError = reconciliation.exceptionOrNull() as? ApiException
            if (httpPostFailureDecision(lookupError?.httpStatus) == HttpPostFailureDecision.COMPLETE_WITH_POST_ERROR) {
                val apiError = postError as? ApiException
                completeFailure(
                    pending,
                    apiError?.errorCode ?: "CONNECTION_FAILED",
                    apiError?.message ?: postError?.message ?: failureMessage
                )
            } else {
                scheduleReconciliationRetry(pending, postError?.message ?: failureMessage)
            }
            return
        }
        recordAck(
            pending,
            requestId = queued.requestId,
            sessionId = queued.sessionId,
            userMessageId = queued.userMessageId
        )
        pollChatJob(pending, failureMessage)
    }

    private suspend fun pollChatJob(pending: PendingWsMessage, failureMessage: String) {
        var lastKnownStatus: String? = null
        repeat(HTTP_FALLBACK_POLL_ATTEMPTS) {
            if (requestTracker.snapshot(pending.clientMessageId) == null) return
            val status = chatRepository.getChatJob(pending.clientMessageId).getOrNull()
            if (status != null) {
                lastKnownStatus = status.status
                if (applyChatJob(pending, status)) return
            }
            delay(HTTP_FALLBACK_POLL_DELAY_MS)
        }
        if (requestTracker.snapshot(pending.clientMessageId) != null) {
            if (shouldKeepReconciling(lastKnownStatus)) {
                scheduleReconciliationRetry(pending, failureMessage)
            } else {
                completeFailure(pending, "CHAT_PROTOCOL_ERROR", "服务器返回了不完整的终态，请稍后刷新会话")
            }
        }
    }

    private fun scheduleReconciliationRetry(pending: PendingWsMessage, failureMessage: String) {
        if (requestTracker.snapshot(pending.clientMessageId) == null) return
        updateUiForPersona(pending.personaId) {
            it.copy(isStreaming = true, error = "回复仍在处理中，正在继续同步状态")
        }
        reconciliationOwner = pending.clientMessageId
        reconciliationJob = viewModelScope.launch {
            delay(RECONCILIATION_RETRY_DELAY_MS)
            if (pendingWsMessage?.clientMessageId != pending.clientMessageId ||
                requestTracker.snapshot(pending.clientMessageId) == null
            ) {
                return@launch
            }
            if (reconciliationOwner == pending.clientMessageId) {
                reconciliationOwner = null
                reconciliationJob = null
            }
            reconcileRequest(pending, allowHttpFallback = false, failureMessage = failureMessage)
        }
    }

    private fun applyChatJob(
        pending: PendingWsMessage,
        job: com.aichat.app.data.model.ChatJobStatusResponse
    ): Boolean {
        if (job.clientMessageId != pending.clientMessageId) return false
        recordAck(pending, job.requestId, job.sessionId, job.userMessageId)
        return when (job.status.lowercase()) {
            "sent" -> {
                val result = job.result ?: return false
                completeSuccess(
                    pending = pending,
                    requestId = job.requestId,
                    sessionId = job.sessionId,
                    userMessageId = job.userMessageId,
                    messageId = result.messageId,
                    content = result.content,
                    messageType = result.messageType,
                    mediaUrl = result.mediaUrl,
                    createdAt = result.createdAt
                )
                true
            }
            "failed" -> {
                val error = job.error
                completeFailure(
                    pending,
                    error?.code ?: "CHAT_INTERNAL_ERROR",
                    error?.message ?: "回复生成失败"
                )
                true
            }
            else -> false
        }
    }

    private fun cleanupStaleSendingMessages() {
        viewModelScope.launch {
            chatDao.markStaleSendingMessages(
                cutoffMillis = System.currentTimeMillis() - STALE_SENDING_TIMEOUT_MS
            )
        }
    }

    private fun retryPendingStream() {
        pendingWsMessage?.let { pending ->
            reconcileRequest(pending, allowHttpFallback = false, failureMessage = "回复状态同步超时")
            return
        }
        val state = _uiState.value
        val sessionId = state.currentSessionId ?: return
        val targetPersonaId = state.personaId
        viewModelScope.launch {
            chatRepository.getPendingReply(sessionId).fold(
                onSuccess = { pending ->
                    val completeMsg = pending.toPendingReplyMessage() ?: return@fold
                    val reply = completeMsg.content
                    if (!reply.isNullOrBlank() && reply != state.messages.lastOrNull()?.content) {
                        val latestState = conversationStates[targetPersonaId] ?: state
                        val updated = latestState.messages.toMutableList()
                        val matchingIndex = completeMsg.id?.let { serverId ->
                            updated.indexOfFirst { it.id == serverId }
                        } ?: -1
                        if (matchingIndex >= 0) updated[matchingIndex] = completeMsg else updated.add(completeMsg)
                        updateUiForPersona(targetPersonaId) {
                            it.copy(messages = updated, isStreaming = false)
                        }
                    }
                },
                onFailure = { /* 无未完成回复 */ }
            )
        }
    }

    fun initChat(personaId: Int, personaName: String, sessionId: Int? = null) {
        val bgColor = chatPreferences.backgroundColor()
        val bgImageUri = chatPreferences.backgroundImageUri()
        val current = _uiState.value
        val sameConversation = sessionId != null &&
            current.personaId == personaId &&
            current.currentSessionId == sessionId

        if (!sameConversation) {
            if (current.personaId > 0) {
                conversationStates[current.personaId] = current
            }
        }

        val cached = conversationStates[personaId]
        // A persona ID can collide with data cached from another backend after the
        // app switches server. Only an explicitly selected server session is safe
        // to reuse; otherwise let loadSessions() resolve the current server state.
        val initialState = if (sessionId == null) ChatUiState() else (cached ?: ChatUiState())
        val next = initialState.copy(
            personaId = personaId,
            personaName = personaName,
            currentSessionId = sessionId,
            backgroundColor = bgColor,
            backgroundImageUri = bgImageUri,
            favoriteMessageKeys = loadFavoriteKeys(),
            isStreaming = if (sameConversation) current.isStreaming else false,
            wsState = if (sameConversation) current.wsState else current.wsState,
            error = null
        )
        _uiState.value = next
        conversationStates[personaId] = next
        if (sameConversation && (current.isStreaming || current.messages.isNotEmpty())) {
            loadPersonaAvatar(personaId)
            loadUserAvatar()
            pollActiveMessages()
            return
        }
        if (sessionId != null) {
            loadSessionHistory(sessionId)
        } else {
            loadSessions()
        }
        loadPersonaAvatar(personaId)
        loadUserAvatar()
        pollActiveMessages()
    }

    private fun loadPersonaAvatar(personaId: Int) {
        viewModelScope.launch {
            personaRepository.getPersona(personaId).fold(
                onSuccess = { persona ->
                    updateUiForPersona(personaId) { it.copy(personaAvatar = persona.avatar ?: "") }
                },
                onFailure = { /* ignore */ }
            )
        }
    }

    private fun loadUserAvatar() {
        viewModelScope.launch {
            val cachedAvatar = tokenManager.getCachedAvatar()
            if (cachedAvatar.isNotBlank()) {
                updateUi { it.copy(userAvatar = cachedAvatar) }
            }
            userRepository.getProfile().fold(
                onSuccess = { user ->
                    tokenManager.saveUser(user)
                    updateUi { it.copy(userAvatar = user.avatar ?: "") }
                },
                onFailure = { /* ignore */ }
            )
        }
    }

    fun setBackgroundColor(color: Int) {
        chatPreferences.setBackgroundColor(color)
        updateUi { it.copy(backgroundColor = color, backgroundImageUri = "") }
    }

    fun setBackgroundImage(uri: String) {
        chatPreferences.setBackgroundImage(uri)
        updateUi { it.copy(backgroundImageUri = uri, backgroundColor = -1) }
    }

    fun clearBackground() {
        chatPreferences.clearBackground()
        updateUi { it.copy(backgroundColor = -1, backgroundImageUri = "") }
    }

    fun loadSessions() {
        val targetPersonaId = _uiState.value.personaId
        viewModelScope.launch {
            val cached = chatDao.getSessionsSnapshot()
            if (cached.isNotEmpty()) {
                updateUiForPersona(targetPersonaId) { it.copy(sessions = cached.map { item -> item.toBrief() }) }
            }
            chatRepository.getSessions().fold(
                onSuccess = { sessions ->
                    chatDao.upsertSessions(sessions.map { it.toLocalEntity() })
                    updateUiForPersona(targetPersonaId) { it.copy(sessions = sessions) }
                    // 自动加载当前角色最近一次会话的聊天记录
                    val personaSessions = sessions
                        .filter { it.personaId == targetPersonaId }
                        .sortedByDescending { it.createdAt }
                    personaSessions.firstOrNull()?.let { latest ->
                        loadSessionHistory(latest.id, targetPersonaId)
                    }
                },
                onFailure = { e ->
                    if (cached.isEmpty()) {
                        updateUiForPersona(targetPersonaId) { it.copy(error = e.message) }
                    }
                }
            )
        }
    }

    private fun loadSessionHistory(sessionId: Int, targetPersonaId: Int = _uiState.value.personaId) {
        viewModelScope.launch {
            updateUiForPersona(targetPersonaId) { it.copy(isLoading = true) }
            val cachedMessages = chatDao.getMessagesSnapshot(sessionId)
            if (cachedMessages.isNotEmpty()) {
                updateUiForPersona(targetPersonaId) {
                    it.copy(
                        currentSessionId = sessionId,
                        messages = cachedMessages.map { item -> item.toUiMessage() },
                        isLoading = false
                    )
                }
            }
            chatRepository.getSessionDetail(sessionId).fold(
                onSuccess = { detail ->
                    if (detail.personaId != targetPersonaId) return@fold
                    chatDao.deleteMessagesForSession(sessionId)
                    chatDao.upsertMessages(detail.messages.map { it.toLocalEntity(sessionId) })
                    val messages = detail.messages.map {
                        ChatMessage(
                            id = it.id,
                            role = it.role,
                            content = displayContentForMessage(it.messageType, it.content),
                            createdAt = it.createdAt,
                            messageType = it.messageType,
                            mediaUrl = it.mediaUrl
                        )
                    }
                    updateUiForPersona(targetPersonaId) {
                        it.copy(
                            currentSessionId = sessionId,
                            messages = messages,
                            isLoading = false
                        )
                    }
                },
                onFailure = { e ->
                    updateUiForPersona(targetPersonaId) { state ->
                        state.copy(
                            isLoading = false,
                            error = if (cachedMessages.isEmpty()) e.message else null
                        )
                    }
                }
            )
        }
    }

    fun selectSession(sessionId: Int) {
        loadSessionHistory(sessionId)
    }

    fun onInputChange(text: String) {
        updateUi { it.copy(inputText = text) }
    }

    fun sendMessage() {
        val state = _uiState.value
        val text = state.inputText.trim()
        if (text.isBlank()) return
        if (state.isStreaming) return

        streamingJob?.cancel()
        streamingJob = null

        val apiConfig = chatPreferences.apiConfig()
        val targetPersonaId = state.personaId
        viewModelScope.launch {
            val prepared = sendMessageUseCase.prepare(
                SendMessageUseCase.Params(
                    personaId = targetPersonaId,
                    sessionId = state.currentSessionId,
                    content = text,
                    personaMode = state.personaMode,
                    roleplayMode = state.roleplayMode,
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            )

            val userMessage = ChatMessage(role = "user", content = text)
            val baseMessages = state.messages + userMessage

            val pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = text,
                messageType = "text",
                mediaUrl = null,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = targetPersonaId,
                provider = apiConfig.provider,
                apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                apiEndpoint = apiConfig.apiEndpoint,
                model = apiConfig.model
            )
            Log.d(logTag, "chat send prepared personaId=$targetPersonaId sessionId=${state.currentSessionId ?: 0} hasToken=${!SessionManager.getAccessTokenSync().isNullOrBlank()}")

            updateUiForPersona(targetPersonaId) {
                it.copy(
                    messages = baseMessages,
                    inputText = "",
                    isStreaming = true,
                    error = null
                )
            }
            queueWsMessage(pending)
        }
    }

    fun sendImage(uri: Uri) {
        val state = _uiState.value
        if (state.personaId <= 0) return
        if (state.isStreaming) {
            updateUi { it.copy(error = "请等当前回复完成后再发送图片") }
            return
        }
        val imageUpload = supportedImageUpload(
            runCatching { getApplication<Application>().contentResolver.getType(uri) }.getOrNull()
        )
        if (imageUpload == null) {
            updateUi { it.copy(error = "仅支持 JPEG、PNG 或 WebP 图片") }
            return
        }
        val targetPersonaId = state.personaId
        val caption = state.inputText.trim()
        viewModelScope.launch {
            updateUiForPersona(targetPersonaId) { it.copy(isLoading = true, error = null) }
            val imageFile = copyUriToCache(
                uri,
                "chat_image_${System.currentTimeMillis()}${imageUpload.extension}"
            )
            if (imageFile == null) {
                updateUiForPersona(targetPersonaId) { it.copy(isLoading = false, error = "图片读取失败") }
                return@launch
            }
            val part = MultipartBody.Part.createFormData(
                "file",
                imageFile.name,
                imageFile.asRequestBody(imageUpload.mimeType.toMediaTypeOrNull())
            )
            chatRepository.uploadChatImage(part).fold(
                onSuccess = { uploaded ->
                    imageFile.delete()
                    sendUploadedImage(targetPersonaId, caption, uploaded.url)
                },
                onFailure = { e ->
                    imageFile.delete()
                    updateUiForPersona(targetPersonaId) {
                        it.copy(isLoading = false, error = e.message ?: "图片上传失败")
                    }
                }
            )
        }
    }

    fun sendVoice(filePath: String) {
        val state = _uiState.value
        if (state.personaId <= 0) return
        if (state.isStreaming) {
            updateUi { it.copy(error = "请等当前回复完成后再发送语音") }
            File(filePath).delete()
            return
        }
        val voiceFile = File(filePath)
        if (!voiceFile.exists() || voiceFile.length() <= 0L) {
            updateUi { it.copy(error = "语音录制失败，请重试") }
            voiceFile.delete()
            return
        }
        val targetPersonaId = state.personaId
        viewModelScope.launch {
            updateUiForPersona(targetPersonaId) { it.copy(isLoading = true, error = null) }
            val part = MultipartBody.Part.createFormData(
                "file",
                voiceFile.name,
                voiceFile.asRequestBody("audio/mp4".toMediaTypeOrNull())
            )
            chatRepository.uploadChatAudio(part).fold(
                onSuccess = { uploaded ->
                    voiceFile.delete()
                    sendUploadedVoice(targetPersonaId, uploaded.url)
                },
                onFailure = { e ->
                    voiceFile.delete()
                    updateUiForPersona(targetPersonaId) {
                        it.copy(isLoading = false, error = e.message ?: "语音上传失败")
                    }
                }
            )
        }
    }

    fun sendVideo(uri: Uri) {
        val state = _uiState.value
        if (state.personaId <= 0) return
        if (state.isStreaming) {
            updateUi { it.copy(error = "请等当前回复完成后再发送视频") }
            return
        }
        val videoUpload = supportedVideoUpload(
            runCatching { getApplication<Application>().contentResolver.getType(uri) }.getOrNull()
        )
        if (videoUpload == null) {
            updateUi { it.copy(error = "仅支持 MP4、MOV、WebM 或 MKV 视频") }
            return
        }
        val targetPersonaId = state.personaId
        val caption = state.inputText.trim()
        viewModelScope.launch {
            updateUiForPersona(targetPersonaId) { it.copy(isLoading = true, error = null) }
            val videoFile = copyUriToCache(
                uri,
                "chat_video_${System.currentTimeMillis()}${videoUpload.extension}"
            )
            if (videoFile == null) {
                updateUiForPersona(targetPersonaId) { it.copy(isLoading = false, error = "视频读取失败") }
                return@launch
            }
            val part = MultipartBody.Part.createFormData(
                "file",
                videoFile.name,
                videoFile.asRequestBody(videoUpload.mimeType.toMediaTypeOrNull())
            )
            chatRepository.uploadChatVideo(part).fold(
                onSuccess = { uploaded ->
                    videoFile.delete()
                    sendUploadedVideo(targetPersonaId, caption, uploaded.url)
                },
                onFailure = { e ->
                    videoFile.delete()
                    updateUiForPersona(targetPersonaId) {
                        it.copy(isLoading = false, error = e.message ?: "视频上传失败")
                    }
                }
            )
        }
    }

    fun sendTransfer(amount: String, note: String) {
        val state = _uiState.value
        if (state.personaId <= 0) return
        if (state.isStreaming) {
            updateUi { it.copy(error = "请等当前回复完成后再发送转账") }
            return
        }
        val payload = JSONObject()
            .put("transfer_id", UUID.randomUUID().toString())
            .put("amount", amount)
            .put("note", note)
            .put("status", "pending")
            .toString()
        val targetPersonaId = state.personaId
        val apiConfig = chatPreferences.apiConfig()
        viewModelScope.launch {
            val prepared = sendMessageUseCase.prepare(
                SendMessageUseCase.Params(
                    personaId = targetPersonaId,
                    sessionId = state.currentSessionId,
                    content = payload,
                    messageType = "transfer",
                    mediaUrl = null,
                    personaMode = state.personaMode,
                    roleplayMode = state.roleplayMode,
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            )
            val userMessage = ChatMessage(
                role = "user",
                content = payload,
                messageType = "transfer"
            )
            val baseMessages = state.messages + userMessage
            val pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = payload,
                messageType = "transfer",
                mediaUrl = null,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = targetPersonaId,
                provider = apiConfig.provider,
                apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                apiEndpoint = apiConfig.apiEndpoint,
                model = apiConfig.model
            )
            updateUiForPersona(targetPersonaId) {
                it.copy(
                    messages = baseMessages,
                    isStreaming = true,
                    error = null
                )
            }
            queueWsMessage(pending)
        }
    }

    fun acceptTransfer(message: ChatMessage) {
        val messageId = message.id ?: run {
            updateUi { it.copy(error = "这条转账消息缺少服务器ID，请刷新聊天后重试") }
            return
        }
        viewModelScope.launch {
            chatRepository.acceptTransfer(messageId).fold(
                onSuccess = { response ->
                    chatDao.updateMessageContentByServerId(
                        serverId = response.messageId,
                        content = response.content,
                        updatedAtMillis = System.currentTimeMillis()
                    )
                    updateUi { state ->
                        state.copy(
                            messages = state.messages.map { item ->
                                if (item.id == response.messageId) item.copy(content = response.content) else item
                            },
                            error = null
                        )
                    }
                },
                onFailure = { e ->
                    updateUi { it.copy(error = e.message ?: "收款失败，请稍后重试") }
                }
            )
        }
    }

    fun requestInputAssist(action: String) {
        val state = _uiState.value
        val source = state.inputText.trim()
        if (source.isBlank()) {
            updateUi { it.copy(error = "请先输入需要 AI 增强的内容") }
            return
        }
        val apiConfig = chatPreferences.apiConfig()
        viewModelScope.launch {
            updateUi { it.copy(error = null) }
            chatRepository.inputAssist(
                InputAssistRequest(
                    text = source,
                    action = action,
                    personaId = state.personaId.takeIf { it > 0 },
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            ).fold(
                onSuccess = { response ->
                    val assisted = response.text.trim()
                    if (assisted.isNotBlank()) {
                        updateUi { it.copy(inputText = assisted, error = null) }
                    }
                },
                onFailure = { e ->
                    updateUi { it.copy(error = e.message ?: "AI 输入增强失败") }
                }
            )
        }
    }

    private fun sendUploadedImage(targetPersonaId: Int, text: String, mediaUrl: String) {
        val state = conversationStates[targetPersonaId] ?: _uiState.value.takeIf { it.personaId == targetPersonaId } ?: return
        val outboundText = text.ifBlank { IMAGE_MESSAGE_PLACEHOLDER }
        val userMessage = ChatMessage(
            role = "user",
            content = text,
            messageType = "image",
            mediaUrl = mediaUrl
        )
        val baseMessages = state.messages + userMessage
        val apiConfig = chatPreferences.apiConfig()

        viewModelScope.launch {
            val prepared = sendMessageUseCase.prepare(
                SendMessageUseCase.Params(
                    personaId = state.personaId,
                    sessionId = state.currentSessionId,
                    content = outboundText,
                    messageType = "image",
                    mediaUrl = mediaUrl,
                    personaMode = state.personaMode,
                    roleplayMode = state.roleplayMode,
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            )
            val pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = outboundText,
                messageType = "image",
                mediaUrl = mediaUrl,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = state.personaId,
                provider = apiConfig.provider,
                apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                apiEndpoint = apiConfig.apiEndpoint,
                model = apiConfig.model
            )
            updateUiForPersona(state.personaId) {
                it.copy(
                    messages = baseMessages,
                    inputText = "",
                    isLoading = false,
                    isStreaming = true,
                    error = null
                )
            }
            queueWsMessage(pending)
        }
    }

    private fun sendUploadedVoice(targetPersonaId: Int, mediaUrl: String) {
        val state = conversationStates[targetPersonaId] ?: _uiState.value.takeIf { it.personaId == targetPersonaId } ?: return
        val userMessage = ChatMessage(
            role = "user",
            content = "",
            messageType = "voice",
            mediaUrl = mediaUrl
        )
        val baseMessages = state.messages + userMessage
        val apiConfig = chatPreferences.apiConfig()

        viewModelScope.launch {
            val prepared = sendMessageUseCase.prepare(
                SendMessageUseCase.Params(
                    personaId = state.personaId,
                    sessionId = state.currentSessionId,
                    content = VOICE_MESSAGE_PLACEHOLDER,
                    messageType = "voice",
                    mediaUrl = mediaUrl,
                    personaMode = state.personaMode,
                    roleplayMode = state.roleplayMode,
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            )
            val pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = VOICE_MESSAGE_PLACEHOLDER,
                messageType = "voice",
                mediaUrl = mediaUrl,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = state.personaId,
                provider = apiConfig.provider,
                apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                apiEndpoint = apiConfig.apiEndpoint,
                model = apiConfig.model
            )
            updateUiForPersona(state.personaId) {
                it.copy(
                    messages = baseMessages,
                    inputText = "",
                    isLoading = false,
                    isStreaming = true,
                    error = null
                )
            }
            queueWsMessage(pending)
        }
    }

    private fun sendUploadedVideo(targetPersonaId: Int, text: String, mediaUrl: String) {
        val state = conversationStates[targetPersonaId] ?: _uiState.value.takeIf { it.personaId == targetPersonaId } ?: return
        val outboundText = text.ifBlank { VIDEO_MESSAGE_PLACEHOLDER }
        val userMessage = ChatMessage(
            role = "user",
            content = text,
            messageType = "video",
            mediaUrl = mediaUrl
        )
        val baseMessages = state.messages + userMessage
        val apiConfig = chatPreferences.apiConfig()

        viewModelScope.launch {
            val prepared = sendMessageUseCase.prepare(
                SendMessageUseCase.Params(
                    personaId = state.personaId,
                    sessionId = state.currentSessionId,
                    content = outboundText,
                    messageType = "video",
                    mediaUrl = mediaUrl,
                    personaMode = state.personaMode,
                    roleplayMode = state.roleplayMode,
                    provider = apiConfig.provider,
                    apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                    apiEndpoint = apiConfig.apiEndpoint,
                    model = apiConfig.model
                )
            )
            val pending = PendingWsMessage(
                clientMessageId = prepared.clientMessageId,
                content = outboundText,
                messageType = "video",
                mediaUrl = mediaUrl,
                baseMessages = baseMessages,
                personaMode = state.personaMode,
                roleplayMode = state.roleplayMode,
                personaId = state.personaId,
                provider = apiConfig.provider,
                apiKey = apiConfig.provider?.let { apiConfig.apiKey },
                apiEndpoint = apiConfig.apiEndpoint,
                model = apiConfig.model
            )
            updateUiForPersona(state.personaId) {
                it.copy(
                    messages = baseMessages,
                    inputText = "",
                    isLoading = false,
                    isStreaming = true,
                    error = null
                )
            }
            queueWsMessage(pending)
        }
    }

    private fun startStreamingTimeout(pending: PendingWsMessage) {
        cancelResultTimeout(pending.clientMessageId)
        val token = requestTracker.armTimeout(pending.clientMessageId, ChatTimeoutKind.RESULT) ?: return
        streamingTimeoutJob = viewModelScope.launch {
            delay(120_000)
            if (!requestTracker.consumeTimeout(pending.clientMessageId, ChatTimeoutKind.RESULT, token)) return@launch
            if (pendingWsMessage?.clientMessageId != pending.clientMessageId) return@launch
            reconcileRequest(
                pending,
                allowHttpFallback = false,
                failureMessage = "回复状态同步超时，请稍后查看会话"
            )
        }
    }

    private fun startAckTimeout(pending: PendingWsMessage) {
        cancelAckTimeout(pending.clientMessageId)
        val token = requestTracker.armTimeout(pending.clientMessageId, ChatTimeoutKind.ACK) ?: return
        ackTimeoutJob = viewModelScope.launch {
            delay(ACK_TIMEOUT_MS)
            if (!requestTracker.consumeTimeout(pending.clientMessageId, ChatTimeoutKind.ACK, token)) return@launch
            if (pendingWsMessage?.clientMessageId != pending.clientMessageId) return@launch
            reconcileRequest(pending, allowHttpFallback = true, failureMessage = "发送状态确认超时")
        }
    }

    private fun cancelAckTimeout(clientMessageId: String) {
        if (requestTracker.cancelTimeout(clientMessageId, ChatTimeoutKind.ACK)) {
            ackTimeoutJob?.cancel()
            ackTimeoutJob = null
        }
    }

    private fun cancelResultTimeout(clientMessageId: String) {
        if (requestTracker.cancelTimeout(clientMessageId, ChatTimeoutKind.RESULT)) {
            streamingTimeoutJob?.cancel()
            streamingTimeoutJob = null
        }
    }

    private fun cancelRequestTimeouts(clientMessageId: String) {
        cancelAckTimeout(clientMessageId)
        cancelResultTimeout(clientMessageId)
    }

    private fun copyUriToCache(uri: Uri, fileName: String): File? {
        return try {
            val context = getApplication<Application>()
            val file = File(context.cacheDir, fileName)
            context.contentResolver.openInputStream(uri)?.use { input ->
                file.outputStream().use { output -> input.copyTo(output) }
            } ?: return null
            file
        } catch (_: Exception) {
            null
        }
    }

    fun onPersonaModeChange(enabled: Boolean) {
        updateUi { it.copy(personaMode = enabled) }
    }

    fun onRoleplayModeChange(enabled: Boolean) {
        updateUi { it.copy(roleplayMode = enabled) }
    }

    fun toggleFavorite(message: ChatMessage) {
        updateUi { it.copy(favoriteMessageKeys = chatPreferences.toggleFavorite(message)) }
    }

    fun clearError() {
        updateUi { it.copy(error = null) }
    }

    private fun loadFavoriteKeys(): Set<String> {
        return chatPreferences.favoriteKeys()
    }

    private fun LocalMessageEntity.toUiMessage(): ChatMessage {
        return ChatMessage(
            id = serverId,
            role = if (role == "ai") "assistant" else role,
            content = displayContentForMessage(messageType, content),
            createdAt = createdAt,
            messageType = messageType,
            mediaUrl = mediaUrl
        )
    }

    private fun com.aichat.app.data.model.MessageItem.toLocalEntity(sessionId: Int): LocalMessageEntity {
        return LocalMessageEntity(
            serverId = id,
            sessionId = sessionId,
            role = role,
            content = content,
            messageType = messageType,
            mediaUrl = mediaUrl,
            status = MessageStatus.SENT.name.lowercase(),
            createdAt = createdAt
        )
    }

    private fun SessionBrief.toLocalEntity(): LocalSessionEntity {
        return LocalSessionEntity(
            id = id,
            personaId = personaId,
            personaName = personaName,
            title = title,
            createdAt = createdAt,
            messageCount = messageCount ?: 0
        )
    }

    private fun LocalSessionEntity.toBrief(): SessionBrief {
        return SessionBrief(
            id = id,
            personaId = personaId,
            personaName = personaName,
            title = title,
            createdAt = createdAt,
            messageCount = messageCount
        )
    }

    // ═══════ Active Messages ═══════

    fun pollActiveMessages() {
        viewModelScope.launch {
            chatRepository.getPendingMessages().fold(
                onSuccess = { messages ->
                    val existingIds = _uiState.value.pendingActiveMessages.map { it.id }.toSet()
                    val newMessages = messages.filter { it.id !in existingIds }
                    updateUi {
                        it.copy(
                            pendingActiveMessages = messages,
                            unreadActiveCount = messages.size
                        )
                    }
                },
                onFailure = { /* 静默失败 — 轮询是可选的 */ }
            )
        }
    }

    fun markActiveMessageRead(messageId: Int) {
        viewModelScope.launch {
            chatRepository.markMessageRead(messageId).fold(
                onSuccess = {
                    val updated = _uiState.value.pendingActiveMessages
                        .filter { it.id != messageId }
                    updateUi {
                        it.copy(
                            pendingActiveMessages = updated,
                            unreadActiveCount = updated.size
                        )
                    }
                },
                onFailure = { /* ignore */ }
            )
        }
    }

    fun markAllActiveMessagesRead() {
        viewModelScope.launch {
            chatRepository.markAllMessagesRead().fold(
                onSuccess = {
                    updateUi {
                        it.copy(
                            pendingActiveMessages = emptyList(),
                            unreadActiveCount = 0
                        )
                    }
                },
                onFailure = { /* ignore */ }
            )
        }
    }

    private fun notificationPersonaName(personaId: Int): String {
        val state = conversationStates[personaId] ?: _uiState.value.takeIf { it.personaId == personaId }
        return state?.personaName?.ifBlank { null } ?: "AI 角色"
    }

    private suspend fun notificationPersonaAvatar(personaId: Int): String? {
        val state = conversationStates[personaId] ?: _uiState.value.takeIf { it.personaId == personaId }
        val cachedAvatar = state?.personaAvatar?.takeIf { it.isNotBlank() }
        if (cachedAvatar != null) return BackendUrlResolver.resolve(cachedAvatar)
        return personaRepository.getPersona(personaId).getOrNull()
            ?.avatar
            ?.let(BackendUrlResolver::resolve)
    }

    private suspend fun loadNotificationAvatar(url: String?): android.graphics.Bitmap? {
        if (url.isNullOrBlank()) return null
        val request = ImageRequest.Builder(getApplication())
            .data(url)
            .allowHardware(false)
            .build()
        val result = ImageLoader(getApplication()).execute(request)
        return (result as? SuccessResult)?.drawable?.toBitmap()
    }

    override fun onCleared() {
        stopHeartbeat()
        closingWsPersonaId = _uiState.value.personaId.takeIf { it > 0 }
        wsClient.removeListener(wsListener)
        super.onCleared()
    }

    companion object {
        private const val IMAGE_MESSAGE_PLACEHOLDER = "__IMAGE_ATTACHMENT__"
        private const val VOICE_MESSAGE_PLACEHOLDER = "__VOICE_ATTACHMENT__"
        private const val VIDEO_MESSAGE_PLACEHOLDER = "__VIDEO_ATTACHMENT__"
        private const val HTTP_FALLBACK_POLL_ATTEMPTS = 24
        private const val HTTP_FALLBACK_POLL_DELAY_MS = 2_500L
        private const val RECONCILIATION_RETRY_DELAY_MS = 15_000L
        private const val ACK_TIMEOUT_MS = 15_000L
        private const val STALE_SENDING_TIMEOUT_MS = 120_000L

        fun favoriteKey(message: ChatMessage): String {
            return "${message.role}|${message.createdAt.orEmpty()}|${message.content.hashCode()}"
        }
    }
}

internal data class SupportedImageUpload(val mimeType: String, val extension: String)
internal data class SupportedVideoUpload(val mimeType: String, val extension: String)

internal fun supportedImageUpload(rawMimeType: String?): SupportedImageUpload? {
    return when (rawMimeType?.substringBefore(';')?.trim()?.lowercase()) {
        "image/jpeg", "image/jpg" -> SupportedImageUpload("image/jpeg", ".jpg")
        "image/png" -> SupportedImageUpload("image/png", ".png")
        "image/webp" -> SupportedImageUpload("image/webp", ".webp")
        else -> null
    }
}

internal fun supportedVideoUpload(rawMimeType: String?): SupportedVideoUpload? {
    return when (rawMimeType?.substringBefore(';')?.trim()?.lowercase()) {
        "video/mp4" -> SupportedVideoUpload("video/mp4", ".mp4")
        "video/quicktime" -> SupportedVideoUpload("video/quicktime", ".mov")
        "video/webm" -> SupportedVideoUpload("video/webm", ".webm")
        "video/x-matroska" -> SupportedVideoUpload("video/x-matroska", ".mkv")
        else -> null
    }
}

private fun Map<String, Any>.toPendingReplyMessage(): ChatMessage? {
    val reply = this["reply"] as? String ?: return null
    if (reply.isBlank()) return null
    return ChatMessage(
        id = this["message_id"].toIntOrNullFromJson(),
        role = "assistant",
        content = reply,
        createdAt = this["created_at"] as? String,
        messageType = this["message_type"] as? String ?: "text",
        mediaUrl = this["media_url"] as? String
    )
}

private fun Any?.toIntOrNullFromJson(): Int? {
    return when (this) {
        is Int -> this
        is Number -> this.toInt()
        is String -> this.toIntOrNull()
        else -> null
    }
}

private fun displayContentForMessage(messageType: String, content: String): String {
    if (messageType == "voice") return ""
    if (messageType == "video") {
        return if (content == "__VIDEO_ATTACHMENT__" || content == "发送了一个视频" || content == "用户发送了一个视频") "" else content
    }
    if (messageType != "image") return content
    return if (
        content == "发送了一张图片" ||
        content == "用户发送了一张图片" ||
        content == "__IMAGE_ATTACHMENT__"
    ) "" else content
}

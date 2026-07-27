package com.aichat.app.chat

import com.aichat.app.BuildConfig
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.net.URLEncoder
import java.util.concurrent.CopyOnWriteArraySet
import java.util.concurrent.TimeUnit
import kotlin.math.min
import kotlin.random.Random
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import timber.log.Timber

enum class WsState {
    CONNECTING, CONNECTED, RECONNECTING, DISCONNECTED
}

interface ChatWebSocketListener {
    fun onStateChanged(state: WsState) {}
    fun onEvent(event: ChatWsEvent) {}
    fun onTransportError(error: ChatTransportError) {}
    fun onClosed(manual: Boolean = false) {}
}

data class ChatTransportError(val code: String, val message: String)

class ChatWebSocketClient(
    private val scope: CoroutineScope,
    private val tokenProvider: () -> String?,
    private val tokenRefresher: () -> String? = { null },
    private val baseUrlProvider: () -> String = { BuildConfig.BASE_URL },
    private val okHttpClient: OkHttpClient = defaultWebSocketHttpClient(),
) {
    private var webSocket: WebSocket? = null
    private val listeners = CopyOnWriteArraySet<ChatWebSocketListener>()
    private var sessionId: Int = 0
    private var reconnectAttempts = 0
    private var reconnectJob: Job? = null
    private var manuallyClosed = false
    private var suppressCloseCallback = false
    private var state: WsState = WsState.DISCONNECTED
    private var connectionOpenedAtMs: Long = 0L
    private var lastMessageAtMs: Long = 0L
    private var socketGeneration: Long = 0L
    private val sentGenerationById = LinkedHashMap<String, Long>()

    fun currentState(): WsState = state

    fun connect(sessionId: Int, listener: ChatWebSocketListener) {
        listeners.add(listener)
        val needsSessionRebind = this.sessionId != sessionId
        if (state == WsState.CONNECTED || state == WsState.CONNECTING || state == WsState.RECONNECTING) {
            if (needsSessionRebind) {
                disconnect(notifyClosed = false)
                this.sessionId = sessionId
                manuallyClosed = false
                suppressCloseCallback = false
                openSocket(WsState.CONNECTING)
                return
            }
            listener.onStateChanged(state)
            if (state == WsState.CONNECTED) listener.onEvent(ChatWsEvent.Connected(this.sessionId))
            return
        }
        this.sessionId = sessionId
        manuallyClosed = false
        suppressCloseCallback = false
        reconnectJob?.cancel()
        openSocket(WsState.CONNECTING)
    }

    fun removeListener(listener: ChatWebSocketListener) {
        listeners.remove(listener)
    }

    fun disconnect(notifyClosed: Boolean = true) {
        socketGeneration += 1
        manuallyClosed = true
        suppressCloseCallback = !notifyClosed
        reconnectJob?.cancel()
        reconnectJob = null
        webSocket?.let {
            it.close(1000, "client closed")
            it.cancel()
        }
        webSocket = null
        setState(WsState.DISCONNECTED)
    }

    fun sendPing(): Boolean {
        return webSocket?.send(JSONObject().put("type", "ping").toString()) ?: false
    }

    fun sendMessage(
        clientMessageId: String,
        content: String,
        personaMode: Boolean,
        roleplayMode: Boolean,
        personaId: Int,
        sessionId: Int? = null,
        messageType: String = "text",
        mediaUrl: String? = null,
        provider: String? = null,
        apiKey: String? = null,
        apiEndpoint: String? = null,
        model: String? = null
    ): Boolean {
        val payload = JSONObject()
            .put("type", "message")
            .put("version", 2)
            .put("client_message_id", clientMessageId)
            .put("content", content)
            .put("message_type", messageType)
            .put("persona_mode", personaMode)
            .put("roleplay_mode", roleplayMode)
            .put("persona_id", personaId)
        sessionId?.takeIf { it > 0 }?.let {
            payload.put("session_id", it)
            payload.put("conversation_id", it)
        }
        mediaUrl?.let { payload.put("media_url", it) }
        provider?.let { payload.put("provider", it) }
        apiKey?.let { payload.put("api_key", it) }
        apiEndpoint?.let { payload.put("api_endpoint", it) }
        model?.let { payload.put("model", it) }
        if (sentGenerationById[clientMessageId] == socketGeneration) return true
        val sent = webSocket?.send(payload.toString()) ?: false
        if (sent) {
            sentGenerationById[clientMessageId] = socketGeneration
            while (sentGenerationById.size > MAX_DEDUPE_IDS) {
                sentGenerationById.remove(sentGenerationById.keys.first())
            }
        }
        return sent
    }

    private fun openSocket(nextState: WsState) {
        val token = tokenProvider()
        if (token.isNullOrBlank()) {
            notifyListeners { it.onTransportError(ChatTransportError("AUTH_FAILED", "登录状态已失效，请重新登录")) }
            setState(WsState.DISCONNECTED)
            return
        }
        setState(nextState)
        val encodedToken = URLEncoder.encode(token, "UTF-8")
        // Derive WS URL from BASE_URL so it adapts to different server IPs
        val wsBase = baseUrlProvider()
            .replace("https://", "wss://")
            .replace("http://", "ws://")
            .trimEnd('/')
        val url = "$wsBase/api/v1/ws/chat/$sessionId?token=$encodedToken"
        Timber.d("ws connect path=/api/v1/ws/chat/%s hasToken=true", sessionId)
        val request = Request.Builder().url(url).build()
        val generation = ++socketGeneration
        webSocket = okHttpClient.newWebSocket(request, SocketListener(generation))
    }

    private fun scheduleReconnect() {
        if (manuallyClosed || reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
            setState(WsState.DISCONNECTED)
            notifyListeners { it.onClosed(manuallyClosed) }
            return
        }
        reconnectJob?.cancel()
        reconnectJob = scope.launch {
            reconnectAttempts += 1
            setState(WsState.RECONNECTING)
            delay(reconnectDelayMs(reconnectAttempts))
            openSocket(WsState.RECONNECTING)
        }
    }

    private fun setState(value: WsState) {
        state = value
        listeners.forEach { listener ->
            try {
                listener.onStateChanged(value)
            } catch (e: Exception) {
                Timber.w(e, "ws state listener callback failed")
            }
        }
    }

    private fun notifyListeners(callback: (ChatWebSocketListener) -> Unit) {
        // OkHttp invokes WebSocketListener on its own executor.  All app listeners mutate
        // view-model state, so serialize their work on viewModelScope's Main dispatcher.
        scope.launch {
            listeners.forEach { listener ->
                try {
                    callback(listener)
                } catch (e: Exception) {
                    Timber.w(e, "ws listener callback failed")
                }
            }
        }
    }

    private inner class SocketListener(private val generation: Long) : WebSocketListener() {
        private fun isCurrent(): Boolean = generation == socketGeneration

        override fun onOpen(webSocket: WebSocket, response: Response) {
            if (!isCurrent()) return
            reconnectAttempts = 0
            connectionOpenedAtMs = System.currentTimeMillis()
            lastMessageAtMs = 0L
            Timber.d(
                "ws opened sessionId=$sessionId httpCode=${response.code} protocol=${response.protocol}"
            )
            setState(WsState.CONNECTED)
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            if (!isCurrent()) return
            lastMessageAtMs = System.currentTimeMillis()
            val eventName = runCatching { JSONObject(text).optString("type", "unknown") }.getOrDefault("parse_error")
            Timber.d("ws message received type=%s bytes=%s sessionId=%s", eventName, text.length, sessionId)
            val event = ChatWsEvent.parse(text)
            if (event is ChatWsEvent.SessionCreated && event.sessionId > 0) {
                sessionId = event.sessionId
            }
            if (event is ChatWsEvent.Error && event.clientMessageId.isNullOrBlank()) {
                notifyListeners { it.onTransportError(ChatTransportError(event.code, event.message)) }
            } else if (event != null && event != ChatWsEvent.Pong) {
                notifyListeners { it.onEvent(event) }
            }
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
            if (!isCurrent()) return
            val wasManual = manuallyClosed
            Timber.d(
                "ws closed code=$code reason=$reason manual=$wasManual lifetimeMs=${socketLifetimeMs()} sinceLastMessageMs=${sinceLastMessageMs()}"
            )
            setState(WsState.DISCONNECTED)
            if (suppressCloseCallback) {
                suppressCloseCallback = false
                return
            }
            notifyListeners { it.onClosed(wasManual) }
            if (!wasManual) {
                scheduleReconnect()
            }
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            if (!isCurrent()) return
            Timber.w(
                t,
                "ws failure type=${t.javaClass.name} message=${t.message} state=$state manual=$manuallyClosed " +
                    "sessionId=$sessionId attempts=$reconnectAttempts httpCode=${response?.code} " +
                    "lifetimeMs=${socketLifetimeMs()} sinceLastMessageMs=${sinceLastMessageMs()}"
            )
            if (manuallyClosed) {
                setState(WsState.DISCONNECTED)
                if (suppressCloseCallback) {
                    suppressCloseCallback = false
                    return
                }
                notifyListeners { it.onClosed(true) }
                return
            }
            if (response?.code == 401) {
                scope.launch {
                    val refreshed = withContext(Dispatchers.IO) { tokenRefresher() }
                    if (refreshed.isNullOrBlank()) {
                        notifyListeners {
                            it.onTransportError(ChatTransportError("AUTH_FAILED", "登录状态已失效，请重新登录"))
                        }
                        setState(WsState.DISCONNECTED)
                    } else {
                        scheduleReconnect()
                    }
                }
                return
            }
            notifyListeners {
                it.onTransportError(ChatTransportError("CONNECTION_FAILED", buildFailureMessage(t, response)))
            }
            if (manuallyClosed) {
                setState(WsState.DISCONNECTED)
                if (suppressCloseCallback) {
                    suppressCloseCallback = false
                    return
                }
                notifyListeners { it.onClosed(true) }
                return
            }
            scheduleReconnect()
        }
    }

    private fun buildFailureMessage(t: Throwable, response: Response?): String {
        val parts = mutableListOf<String>()
        parts.add("${t.javaClass.simpleName}: ${t.message ?: "WebSocket 连接失败"}")
        response?.let {
            parts.add("HTTP ${it.code}")
            it.header("X-Request-ID")?.takeIf { id -> id.isNotBlank() }?.let { id ->
                parts.add("错误ID: $id")
            }
        }
        return parts.joinToString("，")
    }

    private fun socketLifetimeMs(): Long {
        return connectionOpenedAtMs.takeIf { it > 0L }?.let { System.currentTimeMillis() - it } ?: -1L
    }

    private fun sinceLastMessageMs(): Long {
        return lastMessageAtMs.takeIf { it > 0L }?.let { System.currentTimeMillis() - it } ?: -1L
    }

    private fun reconnectDelayMs(attempt: Int): Long {
        val range = reconnectDelayRange(attempt)
        return Random.nextLong(range.first, range.last + 1)
    }

    companion object {
        private const val MAX_RECONNECT_ATTEMPTS = 10
        private const val BASE_RECONNECT_DELAY_MS = 1_000L
        private const val MAX_RECONNECT_DELAY_MS = 60_000L
        private const val MAX_DEDUPE_IDS = 256
    }
}

internal fun reconnectDelayRange(attempt: Int): LongRange {
    val cap = min(60_000L, 1_000L shl (attempt - 1).coerceIn(0, 6))
    return (cap / 2)..cap
}

private fun defaultWebSocketHttpClient(): OkHttpClient = OkHttpClient.Builder()
    .connectTimeout(30, TimeUnit.SECONDS)
    .readTimeout(0, TimeUnit.MILLISECONDS)
    .writeTimeout(30, TimeUnit.SECONDS)
    .pingInterval(30, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true)
    .build()

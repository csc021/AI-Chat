package com.aichat.app.chat

import android.util.Log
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
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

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
    private val tokenProvider: () -> String?
) {
    private val logTag = "SessionChain"
    private val okHttpClient = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.MILLISECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .pingInterval(30, TimeUnit.SECONDS)
        .retryOnConnectionFailure(true)
        .build()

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
        webSocket?.close(1000, "client closed")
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
        return webSocket?.send(payload.toString()) ?: false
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
        val wsBase = BuildConfig.BASE_URL
            .replace("https://", "wss://")
            .replace("http://", "ws://")
            .trimEnd('/')
        val url = "$wsBase/ws/chat/$sessionId?token=$encodedToken"
        Log.d(logTag, "ws connect path=/ws/chat/$sessionId hasToken=true queryToken=true authHeader=false")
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
            delay(RECONNECT_DELAY_MS)
            openSocket(WsState.RECONNECTING)
        }
    }

    private fun setState(value: WsState) {
        state = value
        notifyListeners { it.onStateChanged(value) }
    }

    private fun notifyListeners(callback: (ChatWebSocketListener) -> Unit) {
        // OkHttp invokes WebSocketListener on its own executor.  All app listeners mutate
        // view-model state, so serialize their work on viewModelScope's Main dispatcher.
        scope.launch {
            listeners.forEach { listener ->
                try {
                    callback(listener)
                } catch (e: Exception) {
                    Log.w(logTag, "ws listener callback failed", e)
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
            Log.d(
                logTag,
                "ws opened sessionId=$sessionId httpCode=${response.code} protocol=${response.protocol}"
            )
            setState(WsState.CONNECTED)
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            if (!isCurrent()) return
            lastMessageAtMs = System.currentTimeMillis()
            val eventName = runCatching { JSONObject(text).optString("type", "unknown") }.getOrDefault("parse_error")
            Log.d(logTag, "ws message received type=$eventName bytes=${text.length} sessionId=$sessionId")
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
            Log.d(
                logTag,
                "ws closed code=$code reason=$reason manual=$wasManual lifetimeMs=${socketLifetimeMs()} sinceLastMessageMs=${sinceLastMessageMs()}"
            )
            setState(WsState.DISCONNECTED)
            if (suppressCloseCallback) {
                suppressCloseCallback = false
                return
            }
            notifyListeners { it.onClosed(wasManual) }
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            if (!isCurrent()) return
            Log.w(
                logTag,
                "ws failure type=${t.javaClass.name} message=${t.message} state=$state manual=$manuallyClosed " +
                    "sessionId=$sessionId attempts=$reconnectAttempts httpCode=${response?.code} " +
                    "lifetimeMs=${socketLifetimeMs()} sinceLastMessageMs=${sinceLastMessageMs()}",
                t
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

    companion object {
        @Volatile
        private var shared: ChatWebSocketClient? = null

        fun getInstance(scope: CoroutineScope, tokenProvider: () -> String?): ChatWebSocketClient {
            return shared ?: synchronized(this) {
                shared ?: ChatWebSocketClient(scope, tokenProvider).also { shared = it }
            }
        }

        private const val MAX_RECONNECT_ATTEMPTS = 10
        private const val RECONNECT_DELAY_MS = 5_000L
    }
}

package com.aichat.app.chat

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ChatWebSocketClientIntegrationTest {
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun connectsToVersionedEndpointAndDeduplicatesWithinConnection() {
        val connected = CountDownLatch(1)
        val received = CountDownLatch(1)
        var payload: String? = null
        server.enqueue(
            MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    connected.countDown()
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    payload = text
                    received.countDown()
                }
            })
        )
        val client = ChatWebSocketClient(
            scope = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined),
            tokenProvider = { "test-token" },
            baseUrlProvider = { server.url("/").toString() },
            okHttpClient = OkHttpClient(),
        )

        client.connect(19, object : ChatWebSocketListener {})
        assertTrue(connected.await(3, TimeUnit.SECONDS))
        assertTrue(client.sendMessage("client-1", "hello", true, false, 7, 19))
        assertTrue(client.sendMessage("client-1", "hello", true, false, 7, 19))
        assertTrue(received.await(3, TimeUnit.SECONDS))

        val request = server.takeRequest(3, TimeUnit.SECONDS)
        assertEquals("/api/v1/ws/chat/19?token=test-token", request?.path)
        assertEquals("client-1", JSONObject(requireNotNull(payload)).getString("client_message_id"))
        client.disconnect(notifyClosed = false)
    }
}

package com.aichat.app

import android.os.Bundle
import android.content.Intent
import android.graphics.Bitmap
import androidx.core.graphics.drawable.toBitmap
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.rememberNavController
import com.aichat.app.chat.ChatWebSocketClient
import com.aichat.app.chat.ChatWebSocketListener
import com.aichat.app.chat.ChatWsEvent
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.data.api.RetrofitClient
import com.aichat.app.data.chat.local.ChatPreferenceStore
import com.aichat.app.data.chat.repository.ChatRepository
import com.aichat.app.data.repository.PersonaRepository
import com.aichat.app.data.session.SessionManager
import com.aichat.app.navigation.AppNavGraph
import com.aichat.app.navigation.Screen
import com.aichat.app.notification.NotificationHelper
import com.aichat.app.ui.theme.AIChatAppTheme
import com.aichat.app.viewmodel.AuthViewModel
import kotlinx.coroutines.launch
import coil.ImageLoader
import coil.request.ImageRequest
import coil.request.SuccessResult
import java.util.concurrent.ConcurrentHashMap

class MainActivity : ComponentActivity() {
    private var pendingNotificationTarget by mutableStateOf<NotificationTarget?>(null)
    private val personaRepository by lazy { PersonaRepository() }
    private val chatRepository by lazy { ChatRepository() }
    private val notificationPersonas = ConcurrentHashMap<Int, NotificationPersona>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        RetrofitClient.init(applicationContext)
        NotificationHelper(this).apply {
            createChannel()
            requestPermissionIfNeeded(this@MainActivity)
        }
        pendingNotificationTarget = intent.toNotificationTarget()
        enableEdgeToEdge()

        setContent {
            val context = this
            val prefs = remember { context.getSharedPreferences("chat_prefs", 0) }
            var themeMode by remember { mutableStateOf(prefs.getString("theme_mode", "system") ?: "system") }
            val systemDark = isSystemInDarkTheme()
            val darkTheme = when (themeMode) {
                "light" -> false
                "dark" -> true
                else -> systemDark
            }

            AIChatAppTheme(darkTheme = darkTheme) {
                Surface(modifier = Modifier.fillMaxSize()) {
                    val authViewModel: AuthViewModel = viewModel()
                    val uiState by authViewModel.uiState.collectAsState()
                    val navController = rememberNavController()
                    val chatPreferences = remember { ChatPreferenceStore(this@MainActivity) }
                    val appWsClient = remember {
                        ChatWebSocketClient.getInstance(lifecycleScope) {
                            SessionManager.getAccessTokenSync()
                        }
                    }
                    val appWsListener = remember {
                        object : ChatWebSocketListener {
                            override fun onEvent(event: ChatWsEvent) {
                                if (event !is ChatWsEvent.ActiveMessage) return
                                if (!chatPreferences.notificationsEnabled()) return
                                showActiveMessageNotification(event.personaId, event.content)
                            }
                        }
                    }

                    val startDestination = if (uiState.isLoggedIn) {
                        Screen.PersonaList.route
                    } else {
                        Screen.Login.route
                    }

                    AppNavGraph(
                        navController = navController,
                        authViewModel = authViewModel,
                        startDestination = startDestination,
                        onThemeModeChanged = { themeMode = it }
                    )

                    LaunchedEffect(uiState.isLoggedIn) {
                        if (uiState.isLoggedIn) {
                            appWsClient.connect(0, appWsListener)
                        } else {
                            appWsClient.disconnect(notifyClosed = false)
                        }
                    }

                    DisposableEffect(Unit) {
                        onDispose { appWsClient.removeListener(appWsListener) }
                    }

                    LaunchedEffect(uiState.isLoggedIn, pendingNotificationTarget) {
                        val target = pendingNotificationTarget ?: return@LaunchedEffect
                        if (!uiState.isLoggedIn || target.personaId <= 0) return@LaunchedEffect
                        chatRepository.getPendingMessages().getOrNull()
                            ?.filter { it.personaId == target.personaId }
                            ?.forEach { message -> chatRepository.markMessageRead(message.id) }
                        NotificationHelper(this@MainActivity).cancelPersonaNotifications(target.personaId)
                        navController.navigate(Screen.Chat.createRoute(target.personaId, target.personaName)) {
                            launchSingleTop = true
                        }
                        pendingNotificationTarget = null
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        pendingNotificationTarget = intent.toNotificationTarget()
    }

    private fun Intent?.toNotificationTarget(): NotificationTarget? {
        val personaId = this?.getIntExtra("navigate_to_persona_id", 0) ?: 0
        if (personaId <= 0) return null
        val personaName = this?.getStringExtra("navigate_to_persona_name").orEmpty().ifBlank { "AI 角色" }
        return NotificationTarget(personaId, personaName)
    }

    private fun showActiveMessageNotification(personaId: Int, content: String) {
        val cachedPersona = notificationPersonas[personaId]
        if (cachedPersona != null) {
            lifecycleScope.launch {
                notifyActiveMessage(personaId, cachedPersona, content)
            }
            return
        }

        lifecycleScope.launch {
            val persona = personaRepository.getPersona(personaId)
                .getOrNull()
            val notificationPersona = NotificationPersona(
                name = persona?.name?.takeIf { it.isNotBlank() } ?: "AI 角色",
                avatarUrl = BackendUrlResolver.resolve(persona?.avatar)
            )
            notificationPersonas[personaId] = notificationPersona
            notifyActiveMessage(personaId, notificationPersona, content)
        }
    }

    private suspend fun notifyActiveMessage(
        personaId: Int,
        persona: NotificationPersona,
        content: String
    ) {
        NotificationHelper(this).apply {
            createChannel()
            showMessageNotification(
                personaId = personaId,
                personaName = persona.name,
                message = content,
                avatarBitmap = loadAvatar(persona.avatarUrl),
                summaryLines = listOf(content)
            )
        }
    }

    private suspend fun loadAvatar(url: String?): Bitmap? {
        if (url.isNullOrBlank()) return null
        val request = ImageRequest.Builder(applicationContext)
            .data(url)
            .allowHardware(false)
            .build()
        val result = ImageLoader(applicationContext).execute(request)
        return (result as? SuccessResult)?.drawable?.toBitmap()
    }

    private data class NotificationTarget(val personaId: Int, val personaName: String)
    private data class NotificationPersona(val name: String, val avatarUrl: String?)
}

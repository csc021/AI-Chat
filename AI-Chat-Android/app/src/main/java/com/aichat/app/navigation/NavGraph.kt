package com.aichat.app.navigation

import android.provider.OpenableColumns
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.Icon
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.navArgument
import com.aichat.app.ui.screen.*
import com.aichat.app.ui.theme.Mirror100
import com.aichat.app.ui.theme.Mirror200
import com.aichat.app.ui.theme.MirrorCardBg
import com.aichat.app.ui.theme.MirrorPrimary
import com.aichat.app.ui.theme.Mist700
import com.aichat.app.ui.theme.appDarkTheme
import com.aichat.app.viewmodel.*

sealed class Screen(val route: String) {
    data object Login : Screen("login")
    data object Register : Screen("register")
    data object ForgotPassword : Screen("forgot_password")
    data object PersonaList : Screen("personas")
    data object Upload : Screen("upload")
    data object Profile : Screen("profile")
    data object Chat : Screen("chat/{personaId}/{personaName}?sessionId={sessionId}") {
        fun createRoute(personaId: Int, personaName: String, sessionId: Int? = null): String {
            val base = "chat/$personaId/${Uri.encode(personaName)}"
            return if (sessionId != null) "$base?sessionId=$sessionId" else base
        }
    }
    data object ChatHistory : Screen("chat_history")
    data object About : Screen("about")
    data object Favorites : Screen("favorites")
    data object ApiSettings : Screen("api_settings")
    data object MemoryManagement : Screen("memory/{personaId}/{personaName}") {
        fun createRoute(personaId: Int, personaName: String): String = "memory/$personaId/${Uri.encode(personaName)}"
    }
}

private fun NavHostController.navigateOneLevel(route: String) {
    if (currentBackStackEntry?.destination?.route == route) return
    navigate(route) {
        launchSingleTop = true
    }
}

@Composable
private fun ProfileContent(
    navController: NavHostController,
    authViewModel: AuthViewModel,
    onThemeModeChanged: (String) -> Unit,
    onGoBack: () -> Unit
) {
    val profileViewModel: ProfileViewModel = hiltViewModel()
    val uiState by profileViewModel.uiState.collectAsState()

    LaunchedEffect(uiState.accountDeleted) {
        if (uiState.accountDeleted) {
            authViewModel.logout()
            navController.navigate(Screen.Login.route) {
                popUpTo(0) { inclusive = true }
            }
        }
    }

    ProfileScreen(
        nickname = uiState.nickname,
        phone = uiState.phone,
        email = uiState.email,
        avatar = uiState.avatar,
        conversationCount = uiState.conversationCount,
        usageDays = uiState.usageDays,
        favoriteCount = uiState.favoriteCount,
        isLoading = uiState.isLoading,
        uploadingAvatar = uiState.uploadingAvatar,
        message = uiState.message,
        error = uiState.error,
        showEditDialog = uiState.showEditDialog,
        editField = uiState.editField,
        editValue = uiState.editValue,
        showPasswordDialog = uiState.showPasswordDialog,
        oldPassword = uiState.oldPassword,
        newPassword = uiState.newPassword,
        confirmNewPassword = uiState.confirmNewPassword,
        showThemeDialog = uiState.showThemeDialog,
        themeMode = uiState.themeMode,
        pendingThemeMode = uiState.pendingThemeMode,
        showApiDialog = uiState.showApiDialog,
        apiKey = uiState.apiKey,
        showFavoritesDialog = uiState.showFavoritesDialog,
        favoriteMessages = uiState.favoriteMessages,
        showNotificationsDialog = uiState.showNotificationsDialog,
        notificationsEnabled = uiState.notificationsEnabled,
        replyNotifications = uiState.replyNotifications,
        productNotifications = uiState.productNotifications,
        showPrivacyDialog = uiState.showPrivacyDialog,
        showHelpDialog = uiState.showHelpDialog,
        feedbackContact = uiState.feedbackContact,
        feedbackContent = uiState.feedbackContent,
        onEditClick = profileViewModel::onEditClick,
        onEditValueChange = profileViewModel::onEditValueChange,
        onEditSave = profileViewModel::onEditSave,
        onEditDismiss = profileViewModel::onEditDismiss,
        onChangePasswordClick = profileViewModel::onChangePasswordClick,
        onOldPasswordChange = profileViewModel::onOldPasswordChange,
        onNewPasswordChange = profileViewModel::onNewPasswordChange,
        onConfirmNewPasswordChange = profileViewModel::onConfirmNewPasswordChange,
        onChangePasswordSave = profileViewModel::onChangePasswordSave,
        onPasswordDialogDismiss = profileViewModel::onPasswordDialogDismiss,
        onThemeClick = profileViewModel::onThemeClick,
        onThemeModeChange = profileViewModel::onThemeModeChange,
        onThemeConfirm = {
            onThemeModeChanged(profileViewModel.onThemeConfirm())
        },
        onThemeDismiss = profileViewModel::onThemeDismiss,
        onApiSettingsClick = { navController.navigateOneLevel(Screen.ApiSettings.route) },
        onApiKeyChange = profileViewModel::onApiKeyChange,
        onApiSave = profileViewModel::onApiSave,
        onApiDismiss = profileViewModel::onApiDismiss,
        onFavoritesClick = { navController.navigateOneLevel(Screen.Favorites.route) },
        onFavoritesDismiss = profileViewModel::onFavoritesDismiss,
        onNotificationsClick = profileViewModel::onNotificationsClick,
        onNotificationsDismiss = profileViewModel::onNotificationsDismiss,
        onNotificationsEnabledChange = profileViewModel::onNotificationsEnabledChange,
        onReplyNotificationsChange = profileViewModel::onReplyNotificationsChange,
        onProductNotificationsChange = profileViewModel::onProductNotificationsChange,
        onPrivacyClick = profileViewModel::onPrivacyClick,
        onPrivacyDismiss = profileViewModel::onPrivacyDismiss,
        onDeleteAllChats = profileViewModel::deleteAllChats,
        onDeleteAccount = profileViewModel::deleteAccount,
        onCheckUpdate = profileViewModel::checkUpdate,
        onHelpClick = profileViewModel::onHelpClick,
        onHelpDismiss = profileViewModel::onHelpDismiss,
        onFeedbackContactChange = profileViewModel::onFeedbackContactChange,
        onFeedbackContentChange = profileViewModel::onFeedbackContentChange,
        onSubmitFeedback = profileViewModel::submitFeedback,
        onAvatarSelected = profileViewModel::onAvatarSelected,
        onGoBack = onGoBack,
        onChatHistoryClick = { navController.navigateOneLevel(Screen.ChatHistory.route) },
        onAboutClick = { navController.navigateOneLevel(Screen.About.route) },
        onLogout = {
            authViewModel.logout()
            navController.navigate(Screen.Login.route) {
                popUpTo(0) { inclusive = true }
            }
        }
    )

    if (uiState.showUpdateDialog && uiState.updateInfo != null) {
        UpdateDialog(
            updateInfo = uiState.updateInfo!!,
            downloadProgress = uiState.downloadProgress,
            isDownloading = uiState.isDownloading,
            onDownload = profileViewModel::downloadUpdate,
            onDismiss = profileViewModel::dismissUpdate
        )
    }
}

private enum class MainTab(val label: String) {
    Home("首页"),
    Mine("我的")
}

@Composable
fun AppNavGraph(
    navController: NavHostController,
    authViewModel: AuthViewModel,
    startDestination: String,
    onThemeModeChanged: (String) -> Unit = {}
) {
    val authState by authViewModel.uiState.collectAsState()
    val chatViewModel: ChatViewModel = hiltViewModel()

    // Global session expired handler — redirect to login
    LaunchedEffect(authState.isLoggedIn) {
        if (!authState.isLoggedIn && navController.currentDestination?.route != Screen.Login.route) {
            navController.navigate(Screen.Login.route) {
                popUpTo(0) { inclusive = true }
            }
        }
    }

    NavHost(
        navController = navController,
        startDestination = startDestination,
        enterTransition = {
            slideInHorizontally(animationSpec = tween(220)) { it } + fadeIn(tween(90))
        },
        exitTransition = {
            slideOutHorizontally(animationSpec = tween(220)) { -it / 5 } + fadeOut(tween(90))
        },
        popEnterTransition = {
            slideInHorizontally(animationSpec = tween(220)) { -it / 5 } + fadeIn(tween(90))
        },
        popExitTransition = {
            slideOutHorizontally(animationSpec = tween(220)) { it } + fadeOut(tween(90))
        }
    ) {
        // ========== Login ==========
        composable(Screen.Login.route) {
            val uiState by authViewModel.uiState.collectAsState()

            LaunchedEffect(uiState.isLoggedIn) {
                if (uiState.isLoggedIn) {
                    navController.navigate(Screen.PersonaList.route) {
                        popUpTo(Screen.Login.route) { inclusive = true }
                    }
                }
            }

            LoginScreen(
                account = uiState.account,
                password = uiState.password,
                isLoading = uiState.isLoading,
                termsAgreed = uiState.loginTermsAgreed,
                error = uiState.error,
                onAccountChange = authViewModel::onAccountChange,
                onPasswordChange = authViewModel::onPasswordChange,
                onTermsAgreedChange = authViewModel::onLoginTermsAgreedChange,
                onLogin = authViewModel::login,
                onGoRegister = {
                    navController.navigateOneLevel(Screen.Register.route)
                },
                onGoForgotPassword = {
                    navController.navigateOneLevel(Screen.ForgotPassword.route)
                }
            )
        }

        // ========== Register ==========
        composable(Screen.Register.route) {
            val uiState by authViewModel.uiState.collectAsState()

            LaunchedEffect(uiState.isLoggedIn) {
                if (uiState.isLoggedIn) {
                    navController.navigate(Screen.PersonaList.route) {
                        popUpTo(Screen.Register.route) { inclusive = true }
                    }
                }
            }

            RegisterScreen(
                account = uiState.account,
                password = uiState.password,
                nickname = uiState.nickname,
                confirmPassword = uiState.confirmPassword,
                isLoading = uiState.isLoading,
                termsAgreed = uiState.termsAgreed,
                error = uiState.error,
                onAccountChange = authViewModel::onAccountChange,
                onPasswordChange = authViewModel::onPasswordChange,
                onNicknameChange = authViewModel::onNicknameChange,
                onConfirmPasswordChange = authViewModel::onConfirmPasswordChange,
                onTermsAgreedChange = authViewModel::onTermsAgreedChange,
                onRegister = authViewModel::register,
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== Forgot Password ==========
        composable(Screen.ForgotPassword.route) {
            val uiState by authViewModel.uiState.collectAsState()

            ForgotPasswordScreen(
                account = uiState.account,
                code = uiState.resetCode,
                newPassword = uiState.resetNewPassword,
                confirmPassword = uiState.resetConfirmPassword,
                currentStep = if (uiState.forgotPasswordStep == 0)
                    ResetStep.INPUT_ACCOUNT else ResetStep.INPUT_CODE,
                isLoading = uiState.isLoading,
                message = uiState.resetMessage,
                error = uiState.error,
                onAccountChange = authViewModel::onAccountChange,
                onCodeChange = authViewModel::onResetCodeChange,
                onNewPasswordChange = authViewModel::onResetNewPasswordChange,
                onConfirmPasswordChange = authViewModel::onResetConfirmPasswordChange,
                onSendCode = authViewModel::sendResetCode,
                onVerifyAndReset = authViewModel::verifyAndResetPassword,
                onGoBack = {
                    authViewModel.exitForgotPassword()
                    navController.popBackStack()
                }
            )

            // Navigate back to login after successful reset
            LaunchedEffect(uiState.resetMessage) {
                if (uiState.resetMessage?.contains("成功") == true && uiState.forgotPasswordStep == 0) {
                    navController.popBackStack()
                }
            }
        }

        // ========== Persona List ==========
        composable(Screen.PersonaList.route) {
            var currentTab by remember { mutableStateOf(MainTab.Home) }
            var tabDrag by remember { mutableStateOf(0f) }
            val dark = appDarkTheme()
            Scaffold(
                containerColor = if (dark) Color.Transparent else MirrorCardBg,
                contentWindowInsets = WindowInsets(0),
                bottomBar = {
                    Surface(
                        color = if (dark) Color.Transparent else MirrorCardBg.copy(alpha = 0.92f),
                        tonalElevation = 0.dp,
                        shadowElevation = 0.dp
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .navigationBarsPadding()
                                .height(56.dp),
                            horizontalArrangement = Arrangement.SpaceEvenly,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            MainTabButton(
                                selected = currentTab == MainTab.Home,
                                label = MainTab.Home.label,
                                icon = Icons.Filled.Home,
                                onClick = { currentTab = MainTab.Home }
                            )
                            MainTabButton(
                                selected = currentTab == MainTab.Mine,
                                label = MainTab.Mine.label,
                                icon = Icons.Filled.Person,
                                onClick = { currentTab = MainTab.Mine }
                            )
                        }
                    }
                }
            ) { innerPadding ->
                Box(
                    Modifier
                        .fillMaxSize()
                        .background(if (dark) Color.Transparent else MirrorCardBg)
                        .padding(innerPadding)
                        .pointerInput(currentTab) {
                            detectHorizontalDragGestures(
                                onDragEnd = {
                                    when {
                                        tabDrag < -120f && currentTab == MainTab.Home -> currentTab = MainTab.Mine
                                        tabDrag > 120f && currentTab == MainTab.Mine -> currentTab = MainTab.Home
                                    }
                                    tabDrag = 0f
                                },
                                onDragCancel = { tabDrag = 0f },
                                onHorizontalDrag = { _, dragAmount ->
                                    tabDrag += dragAmount
                                }
                            )
                        }
                ) {
                    AnimatedContent(
                        targetState = currentTab,
                        transitionSpec = {
                            val forward = targetState.ordinal > initialState.ordinal
                            val enterOffset: (Int) -> Int = { width -> if (forward) width else -width }
                            val exitOffset: (Int) -> Int = { width -> if (forward) -width / 4 else width / 4 }
                            (
                                slideInHorizontally(animationSpec = tween(220), initialOffsetX = enterOffset) +
                                    fadeIn(animationSpec = tween(90))
                                ) togetherWith (
                                slideOutHorizontally(animationSpec = tween(220), targetOffsetX = exitOffset) +
                                    fadeOut(animationSpec = tween(90))
                                )
                        },
                        label = "main_tab_transition"
                    ) { tab ->
                        when (tab) {
                            MainTab.Home -> {
                                val personaViewModel: PersonaViewModel = hiltViewModel()
                                val uiState by personaViewModel.uiState.collectAsState()
                                val lifecycleOwner = LocalLifecycleOwner.current

                                val currentEntry by navController.currentBackStackEntryAsState()

                                LaunchedEffect(currentEntry) {
                                    val savedState = currentEntry?.savedStateHandle
                                    val shouldRefresh = savedState?.get<Boolean>("persona_created") ?: false
                                    if (shouldRefresh) {
                                        personaViewModel.loadPersonas()
                                        savedState?.set("persona_created", false)
                                    }
                                }

                                DisposableEffect(lifecycleOwner) {
                                    var hasResumedOnce = false
                                    val observer = LifecycleEventObserver { _, event ->
                                        if (event == Lifecycle.Event.ON_RESUME) {
                                            if (hasResumedOnce) {
                                                personaViewModel.loadPersonas()
                                            } else {
                                                hasResumedOnce = true
                                            }
                                        }
                                    }
                                    lifecycleOwner.lifecycle.addObserver(observer)
                                    onDispose {
                                        lifecycleOwner.lifecycle.removeObserver(observer)
                                    }
                                }

                                LaunchedEffect(uiState.navigateToChat) {
                                    uiState.navigateToChat?.let { persona ->
                                        navController.navigate(
                                            Screen.Chat.createRoute(persona.id, persona.name)
                                        )
                                        personaViewModel.onNavigated()
                                    }
                                }

                                PersonaListScreen(
                                    personas = uiState.personas,
                                    presets = uiState.presets,
                                    showPresets = uiState.showPresets,
                                    creatingPreset = uiState.creatingPreset,
                                    isLoading = uiState.isLoading,
                                    error = uiState.error,
                                    onPersonaClick = personaViewModel::onPersonaClicked,
                                    onDeletePersona = personaViewModel::deletePersona,
                                    onUploadClick = {
                                        navController.navigateOneLevel(Screen.Upload.route)
                                    },
                                    onShowPresets = personaViewModel::loadPresets,
                                    onCreateFromPreset = personaViewModel::createFromPreset,
                                    onUpdatePersona = personaViewModel::updatePersona,
                                    onProfileClick = {
                                        currentTab = MainTab.Mine
                                    },
                                    onLogout = {
                                        authViewModel.logout()
                                        navController.navigate(Screen.Login.route) {
                                            popUpTo(0) { inclusive = true }
                                        }
                                    }
                                )
                            }
                            MainTab.Mine -> {
                                ProfileContent(
                                    navController = navController,
                                    authViewModel = authViewModel,
                                    onThemeModeChanged = onThemeModeChanged,
                                    onGoBack = { currentTab = MainTab.Home }
                                )
                            }
                        }
                    }
                }
            }
        }

        // ========== Upload (Create Persona) ==========
        composable(Screen.Upload.route) {
            val uploadViewModel: UploadViewModel = hiltViewModel()
            val uiState by uploadViewModel.uiState.collectAsState()
            val context = LocalContext.current

            val filePickerLauncher = rememberLauncherForActivityResult(
                contract = ActivityResultContracts.OpenDocument()
            ) { uri ->
                uri?.let {
                    var fileName = "unknown.txt"
                    context.contentResolver.query(it, null, null, null, null)?.use { cursor ->
                        val nameIndex = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                        if (cursor.moveToFirst() && nameIndex >= 0) {
                            fileName = cursor.getString(nameIndex)
                        }
                    }
                    uploadViewModel.onFileSelected(it, fileName)
                }
            }

            LaunchedEffect(uiState.uploadSuccess) {
                if (uiState.uploadSuccess) {
                    navController.previousBackStackEntry
                        ?.savedStateHandle
                        ?.set("persona_created", true)
                    navController.popBackStack()
                }
            }

            UploadScreen(
                personaName = uiState.personaName,
                isUploading = uiState.isUploading,
                selectedFileName = uiState.selectedFileName,
                selectedAvatarUri = uiState.selectedAvatarUri,
                uploadError = uiState.uploadError,
                consentAgreed = uiState.consentAgreed,
                onNameChange = uploadViewModel::onNameChange,
                onConsentChange = uploadViewModel::onConsentChange,
                onSelectFile = {
                    filePickerLauncher.launch(
                        arrayOf(
                            "text/plain",
                            "text/html",
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            "application/msword",
                            "*/*"
                        )
                    )
                },
                onUpload = { uri -> uploadViewModel.uploadFile(uri) },
                onAvatarSelected = uploadViewModel::onAvatarSelected,
                selectedUri = uiState.selectedUri,
                onCancel = { navController.popBackStack() }
            )
        }

        // ========== Profile ==========
        composable(Screen.Profile.route) {
            ProfileContent(
                navController = navController,
                authViewModel = authViewModel,
                onThemeModeChanged = onThemeModeChanged,
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== Chat History ==========
        composable(Screen.ChatHistory.route) {
            ChatHistoryScreen(
                onSessionClick = { sessionId, personaId, personaName ->
                    navController.navigate(Screen.Chat.createRoute(personaId, personaName, sessionId))
                },
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== Favorites ==========
        composable(Screen.Favorites.route) {
            val favoritesViewModel: FavoritesViewModel = hiltViewModel()
            val uiState by favoritesViewModel.uiState.collectAsState()
            FavoritesScreen(
                query = uiState.query,
                favorites = uiState.favorites,
                onQueryChange = favoritesViewModel::onQueryChange,
                onDelete = favoritesViewModel::deleteFavorite,
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== API Settings ==========
        composable(Screen.ApiSettings.route) {
            val apiSettingsViewModel: ApiSettingsViewModel = hiltViewModel()
            val uiState by apiSettingsViewModel.uiState.collectAsState()
            ApiSettingsScreen(
                state = uiState,
                onProviderChange = apiSettingsViewModel::selectProvider,
                onEndpointChange = apiSettingsViewModel::onEndpointChange,
                onApiKeyChange = apiSettingsViewModel::onApiKeyChange,
                onModelChange = apiSettingsViewModel::onModelChange,
                onToggleApiKey = apiSettingsViewModel::toggleApiKeyVisible,
                onRefresh = apiSettingsViewModel::refreshStatus,
                onPing = apiSettingsViewModel::pingSelected,
                onSave = apiSettingsViewModel::save,
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== About ==========
        composable(Screen.About.route) {
            AboutScreen(
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== Memory Management ==========
        composable(
            route = Screen.MemoryManagement.route,
            arguments = listOf(
                navArgument("personaId") { type = NavType.IntType },
                navArgument("personaName") { type = NavType.StringType }
            )
        ) { backStackEntry ->
            val personaId = backStackEntry.arguments?.getInt("personaId") ?: 0
            val personaName = backStackEntry.arguments?.getString("personaName") ?: ""
            val memoryViewModel: MemoryManagementViewModel = hiltViewModel()
            val uiState by memoryViewModel.uiState.collectAsState()
            LaunchedEffect(personaId, personaName) {
                memoryViewModel.init(personaId, personaName)
            }
            MemoryManagementScreen(
                state = uiState,
                onTypeChange = memoryViewModel::selectType,
                onOpenEditor = memoryViewModel::openEditor,
                onEdit = memoryViewModel::edit,
                onCloseEditor = memoryViewModel::closeEditor,
                onTitleChange = memoryViewModel::onTitleChange,
                onDescriptionChange = memoryViewModel::onDescriptionChange,
                onEventTypeChange = memoryViewModel::onEventTypeChange,
                onImportanceChange = memoryViewModel::onImportanceChange,
                onEventTimeChange = memoryViewModel::onEventTimeChange,
                onSave = memoryViewModel::save,
                onDelete = memoryViewModel::delete,
                onConfirm = memoryViewModel::confirmMemory,
                onReject = memoryViewModel::rejectMemory,
                onGoBack = { navController.popBackStack() }
            )
        }

        // ========== Chat ==========
        composable(
            route = Screen.Chat.route,
            arguments = listOf(
                navArgument("personaId") { type = NavType.IntType },
                navArgument("personaName") { type = NavType.StringType },
                navArgument("sessionId") {
                    type = NavType.IntType
                    defaultValue = -1
                }
            )
        ) { backStackEntry ->
            val personaId = backStackEntry.arguments?.getInt("personaId") ?: 0
            val personaName = backStackEntry.arguments?.getString("personaName") ?: ""
            val sessionId = backStackEntry.arguments?.getInt("sessionId")?.takeIf { it > 0 }

            val uiState by chatViewModel.uiState.collectAsState()
            val context = LocalContext.current

            // Image picker for background
            val imagePickerLauncher = rememberLauncherForActivityResult(
                contract = ActivityResultContracts.OpenDocument()
            ) { uri ->
                uri?.let { imageUri ->
                    // Copy to persistent location
                    try {
                        val inputStream = context.contentResolver.openInputStream(imageUri)
                        val fileName = "bg_${System.currentTimeMillis()}.jpg"
                        val outputFile = java.io.File(context.filesDir, fileName)
                        inputStream?.use { input ->
                            outputFile.outputStream().use { output ->
                                input.copyTo(output)
                            }
                        }
                        inputStream?.close()
                        chatViewModel.setBackgroundImage(outputFile.absolutePath)
                    } catch (e: Exception) {
                        // fallback: use content URI
                        chatViewModel.setBackgroundImage(imageUri.toString())
                    }
                }
            }

            val attachmentPickerLauncher = rememberLauncherForActivityResult(
                contract = ActivityResultContracts.OpenDocument()
            ) { uri ->
                uri?.let { chatViewModel.sendImage(it) }
            }

            val videoPickerLauncher = rememberLauncherForActivityResult(
                contract = ActivityResultContracts.OpenDocument()
            ) { uri ->
                uri?.let { chatViewModel.sendVideo(it) }
            }

            LaunchedEffect(personaId, personaName, sessionId) {
                chatViewModel.initChat(personaId, personaName, sessionId)
            }

            ChatScreen(
                personaName = personaName,
                personaAvatar = uiState.personaAvatar,
                userAvatar = uiState.userAvatar,
                messages = uiState.messages,
                inputText = uiState.inputText,
                isStreaming = uiState.isStreaming,
                personaMode = uiState.personaMode,
                roleplayMode = uiState.roleplayMode,
                backgroundColor = uiState.backgroundColor,
                backgroundImageUri = uiState.backgroundImageUri,
                favoriteMessageKeys = uiState.favoriteMessageKeys,
                error = uiState.error,
                onInputChange = chatViewModel::onInputChange,
                onPersonaModeChange = chatViewModel::onPersonaModeChange,
                onRoleplayModeChange = chatViewModel::onRoleplayModeChange,
                onBackgroundColorChange = chatViewModel::setBackgroundColor,
                onBackgroundImageChange = { imagePickerLauncher.launch(arrayOf("image/*")) },
                onAttachmentClick = {
                    attachmentPickerLauncher.launch(arrayOf("image/*"))
                },
                onVideoAttachmentClick = {
                    videoPickerLauncher.launch(arrayOf("video/*"))
                },
                onClearBackground = chatViewModel::clearBackground,
                onToggleFavorite = chatViewModel::toggleFavorite,
                onMemoryManagementClick = {
                    navController.navigateOneLevel(Screen.MemoryManagement.createRoute(personaId, personaName))
                },
                onTransferSend = chatViewModel::sendTransfer,
                onTransferAccept = chatViewModel::acceptTransfer,
                onInputAssist = chatViewModel::requestInputAssist,
                onVoiceSend = chatViewModel::sendVoice,
                onSend = chatViewModel::sendMessage,
                onGoBack = { navController.popBackStack() }
            )
        }
    }
}

@Composable
private fun MainTabButton(
    selected: Boolean,
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit
) {
    val color = if (selected) MirrorPrimary else Mist700
    Column(
        modifier = Modifier
            .height(52.dp)
            .clickable(onClick = onClick)
            .padding(horizontal = 40.dp, vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Icon(icon, contentDescription = label, tint = color)
        Text(label, color = color, fontSize = 11.sp)
    }
}

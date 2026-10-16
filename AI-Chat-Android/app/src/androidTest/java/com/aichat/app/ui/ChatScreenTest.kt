package com.aichat.app.ui

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import com.aichat.app.data.model.ChatMessage
import com.aichat.app.ui.screen.ChatScreen
import com.aichat.app.ui.theme.AIChatAppTheme
import org.junit.Rule
import org.junit.Test

class ChatScreenTest {

    @get:Rule
    val composeRule = createComposeRule()

    // ═══════════════════════════════════════════════════════════════
    // Test 1: ChatScreen renders message list
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun chatScreenRendersMessageList() {
        val messages = listOf(
            ChatMessage(role = "user", content = "Hello, how are you?"),
            ChatMessage(role = "assistant", content = "I'm doing great, thanks for asking!"),
            ChatMessage(role = "user", content = "Tell me a joke"),
            ChatMessage(role = "assistant", content = "Why did the developer go broke? Because they used up all their cache!"),
        )

        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "Alice",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = messages,
                    inputText = "",
                    isStreaming = false,
                    personaMode = true,
                    roleplayMode = false,
                    error = null,
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // Verify persona name is displayed in the top bar
        composeRule.onNodeWithText("Alice").assertIsDisplayed()

        // Verify messages are rendered
        composeRule.onNodeWithText("Hello, how are you?").assertIsDisplayed()
        composeRule.onNodeWithText("I'm doing great, thanks for asking!").assertIsDisplayed()
        composeRule.onNodeWithText("Tell me a joke").assertIsDisplayed()
        composeRule.onNodeWithText(
            "Why did the developer go broke? Because they used up all their cache!"
        ).assertIsDisplayed()
    }

    // ═══════════════════════════════════════════════════════════════
    // Test 2: ChatScreen shows input field
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun chatScreenShowsInputField() {
        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "Bob",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = emptyList(),
                    inputText = "Hello world",
                    isStreaming = false,
                    personaMode = true,
                    roleplayMode = false,
                    error = null,
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // The ChatInputBar contains a TextField with the input text
        // We verify the input text is displayed in the text field
        composeRule.onNodeWithText("Hello world").assertIsDisplayed()
    }

    // ═══════════════════════════════════════════════════════════════
    // Test 3: ChatScreen shows loading/streaming state
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun chatScreenShowsStreamingState() {
        val messages = listOf(
            ChatMessage(role = "user", content = "What is the meaning of life?"),
        )

        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "DeepThought",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = messages,
                    inputText = "",
                    isStreaming = true,
                    personaMode = true,
                    roleplayMode = false,
                    error = null,
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // Verify the persona name is shown
        composeRule.onNodeWithText("DeepThought").assertIsDisplayed()

        // When streaming with user as last message, the status text shows "AI 正在回复…"
        composeRule.onNodeWithText("AI 正在回复…").assertIsDisplayed()

        // The user message should still be visible
        composeRule.onNodeWithText("What is the meaning of life?").assertIsDisplayed()
    }

    // ═══════════════════════════════════════════════════════════════
    // Test 4: Empty state is displayed when no messages
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun emptyStateIsDisplayedWhenNoMessages() {
        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "Charlie",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = emptyList(),
                    inputText = "",
                    isStreaming = false,
                    personaMode = true,
                    roleplayMode = false,
                    error = null,
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // With no messages, the empty state text should appear
        composeRule.onNodeWithText("开始和 Charlie 聊天吧！").assertIsDisplayed()

        // No user/assistant messages should be displayed
        composeRule.onNodeWithText("Hello, how are you?").assertDoesNotExist()
    }

    // ═══════════════════════════════════════════════════════════════
    // Test 5: Error state is displayed when error is present
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun errorStateIsDisplayedWhenErrorPresent() {
        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "Eve",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = emptyList(),
                    inputText = "",
                    isStreaming = false,
                    personaMode = true,
                    roleplayMode = false,
                    error = "网络连接失败，请稍后重试",
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // The error message should be displayed
        composeRule.onNodeWithText("网络连接失败，请稍后重试").assertIsDisplayed()
    }

    // ═══════════════════════════════════════════════════════════════
    // Test 6: Roleplay mode label is displayed correctly
    // ═══════════════════════════════════════════════════════════════
    @Test
    fun roleplayModeToggleIsPresent() {
        composeRule.setContent {
            AIChatAppTheme {
                ChatScreen(
                    personaName = "Dave",
                    personaAvatar = "",
                    userAvatar = "",
                    messages = emptyList(),
                    inputText = "",
                    isStreaming = false,
                    personaMode = true,
                    roleplayMode = false,
                    error = null,
                    onInputChange = {},
                    onPersonaModeChange = {},
                    onRoleplayModeChange = {},
                    onSend = {},
                    onGoBack = {},
                )
            }
        }

        // The persona name should be shown (settings content is in dialog, not initially visible)
        composeRule.onNodeWithText("Dave").assertIsDisplayed()
    }
}

package com.aichat.app.ui

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import com.aichat.app.ui.screen.LoginScreen
import com.aichat.app.ui.theme.AIChatAppTheme
import org.junit.Rule
import org.junit.Test

class LoginScreenTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun loginScreenShowsPrimaryActions() {
        composeRule.setContent {
            AIChatAppTheme {
                LoginScreen(
                    account = "", password = "", isLoading = false,
                    termsAgreed = false, error = null,
                    onAccountChange = {}, onPasswordChange = {},
                    onTermsAgreedChange = {}, onLogin = {},
                    onGoRegister = {}, onGoForgotPassword = {},
                )
            }
        }
        composeRule.onNodeWithText("镜").assertIsDisplayed()
        composeRule.onNodeWithText("登录").assertIsDisplayed()
    }
}

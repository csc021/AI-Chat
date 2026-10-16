package com.aichat.app.viewmodel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ApiSettingsReducerTest {
    @Test
    fun `editing draft does not change active and invalidates old ping`() {
        val active = ApiSettingsConfig(provider = "zhipu")
        val validated = ApiSettingsUiState(
            activeConfig = active,
            draftConfig = active,
            validationState = ApiValidationState.VALID,
            validatedFingerprint = fingerprint(active)
        )

        val changed = invalidateValidation(validated, active.copy(provider = "deepseek"))

        assertEquals("zhipu", changed.activeConfig.provider)
        assertEquals("deepseek", changed.draftConfig.provider)
        assertEquals(ApiValidationState.UNVALIDATED, changed.validationState)
        assertNull(changed.validatedFingerprint)
    }

    @Test
    fun `stale ping result cannot validate changed draft`() {
        val tested = ApiSettingsConfig(provider = "zhipu")
        val state = ApiSettingsUiState(
            activeConfig = tested,
            draftConfig = tested.copy(provider = "deepseek"),
            isTesting = true
        )

        val result = applyValidationResult(state, fingerprint(tested), true, "ok", "failed")

        assertEquals(ApiValidationState.UNVALIDATED, result.validationState)
        assertFalse(result.isTesting)
    }

    @Test
    fun `busy state prevents validated draft commit`() {
        val active = ApiSettingsConfig(provider = "zhipu")
        val draft = active.copy(provider = "deepseek")
        val state = ApiSettingsUiState(
            activeConfig = active,
            draftConfig = draft,
            validationState = ApiValidationState.VALID,
            validatedFingerprint = fingerprint(draft),
            chatBusy = true
        )

        assertFalse(state.canSave)
        assertEquals(active, commitValidatedDraft(state).activeConfig)
    }

    @Test
    fun `valid custom config is committable`() {
        val active = ApiSettingsConfig(provider = "zhipu")
        val draft = ApiSettingsConfig("custom", "https://api.test/v1/", "secret", "model")
        val state = ApiSettingsUiState(
            activeConfig = active,
            draftConfig = draft,
            validationState = ApiValidationState.VALID,
            validatedFingerprint = fingerprint(draft)
        )

        assertNull(validateDraft(draft))
        assertTrue(state.canSave)
        assertEquals(draft, commitValidatedDraft(state).activeConfig)
    }
}

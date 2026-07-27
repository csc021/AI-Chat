package com.aichat.app.domain.chat

import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.local.ChatDao
import com.aichat.app.data.local.LocalMessageEntity
import com.aichat.app.domain.chat.usecase.SendMessageUseCase
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class SendMessageUseCaseTest {
    @Test
    fun preparePersistsSendingMessageAndBuildsVersionedPayload() = runTest {
        val repository = mockk<IChatRepository>(relaxed = true)
        val dao = mockk<ChatDao>()
        coEvery { dao.upsertMessage(any()) } returns 42L
        val useCase = SendMessageUseCase(repository, dao)

        val prepared = useCase.prepare(
            SendMessageUseCase.Params(
                personaId = 7,
                sessionId = 11,
                content = "hello",
                roleplayMode = true,
            )
        )

        assertEquals(42L, prepared.localMessageId)
        assertEquals(11, prepared.sessionId)
        assertEquals(2, prepared.wsPayload["version"])
        assertEquals(7, prepared.wsPayload["persona_id"])
        assertNotNull(prepared.wsPayload["client_message_id"])
        coVerify(exactly = 1) {
            dao.upsertMessage(match<LocalMessageEntity> {
                it.content == "hello" && it.status == "sending" && it.replyStatus == "queued"
            })
        }
    }
}

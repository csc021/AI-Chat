package com.aichat.app.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ChatDao {
    @Query("SELECT * FROM local_sessions ORDER BY createdAt DESC")
    fun observeSessions(): Flow<List<LocalSessionEntity>>

    @Query("SELECT * FROM local_messages WHERE sessionId = :sessionId ORDER BY localId ASC")
    fun observeMessages(sessionId: Int): Flow<List<LocalMessageEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertSessions(items: List<LocalSessionEntity>)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertMessage(item: LocalMessageEntity): Long

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertMessages(items: List<LocalMessageEntity>)

    @Query("SELECT * FROM local_sessions ORDER BY createdAt DESC")
    suspend fun getSessionsSnapshot(): List<LocalSessionEntity>

    @Query("SELECT * FROM local_messages WHERE sessionId = :sessionId ORDER BY localId ASC")
    suspend fun getMessagesSnapshot(sessionId: Int): List<LocalMessageEntity>

    @Query("""
        UPDATE local_messages
        SET serverId = COALESCE(:serverId, serverId), requestId = COALESCE(:requestId, requestId),
            status = 'sent', replyStatus = 'generating', updatedAtMillis = :updatedAtMillis
        WHERE clientMessageId = :clientMessageId AND role = 'user'
            AND status != 'failed' AND replyStatus != 'failed'
    """)
    suspend fun markMessageAcked(
        clientMessageId: String,
        serverId: Int?,
        requestId: String? = null,
        updatedAtMillis: Long = System.currentTimeMillis()
    )

    @Query("""
        UPDATE local_messages SET status = 'failed', replyStatus = 'failed',
            replyErrorCode = :errorCode, replyErrorMessage = :errorMessage, updatedAtMillis = :updatedAtMillis
        WHERE clientMessageId = :clientMessageId AND role = 'user' AND status != 'sent'
    """)
    suspend fun markMessageDeliveryFailed(
        clientMessageId: String,
        errorCode: String,
        errorMessage: String,
        updatedAtMillis: Long = System.currentTimeMillis()
    )

    @Query("""
        UPDATE local_messages SET replyStatus = 'failed', replyErrorCode = :errorCode,
            replyErrorMessage = :errorMessage, updatedAtMillis = :updatedAtMillis
        WHERE clientMessageId = :clientMessageId AND role = 'user' AND replyStatus != 'sent'
    """)
    suspend fun markReplyFailed(
        clientMessageId: String,
        errorCode: String,
        errorMessage: String,
        updatedAtMillis: Long = System.currentTimeMillis()
    )

    @Query("""
        UPDATE local_messages SET replyStatus = 'sent', replyErrorCode = NULL,
            replyErrorMessage = NULL, updatedAtMillis = :updatedAtMillis
        WHERE clientMessageId = :clientMessageId AND role = 'user' AND replyStatus != 'failed'
    """)
    suspend fun markReplySent(clientMessageId: String, updatedAtMillis: Long = System.currentTimeMillis())

    @Query("SELECT localId FROM local_messages WHERE replyToClientMessageId = :clientMessageId AND role = 'assistant' LIMIT 1")
    suspend fun findReplyLocalId(clientMessageId: String): Long?

    @androidx.room.Transaction
    suspend fun upsertReply(clientMessageId: String, item: LocalMessageEntity): Long {
        val existingId = findReplyLocalId(clientMessageId)
        return upsertMessage(item.copy(localId = existingId ?: 0L, replyToClientMessageId = clientMessageId))
    }

    @Query("UPDATE local_messages SET status = :status, updatedAtMillis = :updatedAtMillis WHERE status = 'sending' AND updatedAtMillis < :cutoffMillis")
    suspend fun markStaleSendingMessages(cutoffMillis: Long, status: String = "failed", updatedAtMillis: Long = System.currentTimeMillis())

    @Query("UPDATE local_messages SET sessionId = :serverSessionId WHERE clientMessageId = :clientMessageId")
    suspend fun rebindMessageSession(clientMessageId: String, serverSessionId: Int)

    @Query("UPDATE local_messages SET content = :content, updatedAtMillis = :updatedAtMillis WHERE serverId = :serverId")
    suspend fun updateMessageContentByServerId(
        serverId: Int,
        content: String,
        updatedAtMillis: Long = System.currentTimeMillis()
    )

    @Query("DELETE FROM local_messages WHERE sessionId = :sessionId")
    suspend fun deleteMessagesForSession(sessionId: Int)
}

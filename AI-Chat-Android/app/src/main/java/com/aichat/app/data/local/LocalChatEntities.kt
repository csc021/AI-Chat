package com.aichat.app.data.local

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "local_sessions",
    indices = [Index("personaId")]
)
data class LocalSessionEntity(
    @PrimaryKey val id: Int,
    val personaId: Int,
    val personaName: String,
    val title: String,
    val createdAt: String,
    val messageCount: Int = 0,
    val updatedAtMillis: Long = System.currentTimeMillis()
)

@Entity(
    tableName = "local_messages",
    indices = [Index("sessionId"), Index("clientMessageId"), Index("replyToClientMessageId")]
)
data class LocalMessageEntity(
    @PrimaryKey(autoGenerate = true) val localId: Long = 0,
    val serverId: Int? = null,
    val sessionId: Int,
    val clientMessageId: String? = null,
    val replyToClientMessageId: String? = null,
    val requestId: String? = null,
    val role: String,
    val content: String,
    val messageType: String = "text",
    val mediaUrl: String? = null,
    val status: String = "sent",
    val replyStatus: String? = null,
    val replyErrorCode: String? = null,
    val replyErrorMessage: String? = null,
    val createdAt: String? = null,
    val updatedAtMillis: Long = System.currentTimeMillis()
)

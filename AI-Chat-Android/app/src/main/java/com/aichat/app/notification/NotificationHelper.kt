package com.aichat.app.notification

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.aichat.app.MainActivity
import com.aichat.app.R

/**
 * 通知栏 + 锁屏通知管理
 *
 * - 创建通知渠道 "AI 角色消息"
 * - 构建通知（角色名 + 消息内容 + 角色头像）
 * - 锁屏可见（VISIBILITY_PUBLIC）
 * - 点击通知跳转对应聊天页
 * - 多消息 InboxStyle 折叠
 */
class NotificationHelper(private val context: Context) {

    companion object {
        const val CHANNEL_ID = "ai_persona_messages"
        const val CHANNEL_NAME = "AI 角色消息"
        const val CHANNEL_DESC = "AI 角色主动发送的消息和回复提醒"

        // 不同角色的通知 ID 分组，避免互相覆盖
        private var notificationIdCounter = 1000
        private val personaNotificationIds = mutableMapOf<Int, Int>()

        fun getNotificationId(personaId: Int): Int {
            return personaNotificationIds.getOrPut(personaId) { ++notificationIdCounter }
        }
    }

    /**
     * 创建通知渠道（应在 Application.onCreate 或首次使用时调用）
     */
    fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                CHANNEL_NAME,
                NotificationManager.IMPORTANCE_HIGH  // 高优先级 = 锁屏可见 + 弹出提示
            ).apply {
                description = CHANNEL_DESC
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC  // 锁屏显示完整内容
                enableVibration(true)
                setShowBadge(true)
            }
            val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            manager.createNotificationChannel(channel)
        }
    }

    /**
     * 请求通知权限（Android 13+）
     */
    fun requestPermissionIfNeeded(activity: android.app.Activity, requestCode: Int = 1001): Boolean {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                activity.requestPermissions(
                    arrayOf(Manifest.permission.POST_NOTIFICATIONS),
                    requestCode
                )
                return false
            }
        }
        return true
    }

    /**
     * 发送 AI 角色消息通知
     *
     * @param personaId   角色 ID
     * @param personaName 角色名称
     * @param message     消息内容
     * @param avatarBitmap 角色头像，用于通知的大图标
     * @param summaryLines 多条消息的内容列表（用于 InboxStyle 折叠）
     */
    fun showMessageNotification(
        personaId: Int,
        personaName: String,
        message: String,
        avatarBitmap: Bitmap? = null,
        summaryLines: List<String> = emptyList()
    ) {
        val notificationId = getNotificationId(personaId)

        // 点击通知 → 打开 MainActivity（可通过 deep link 扩展为跳转特定聊天）
        val intent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra("navigate_to_persona_id", personaId)
            putExtra("navigate_to_persona_name", personaName)
        }

        val pendingIntent = PendingIntent.getActivity(
            context,
            personaId,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val builder = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setLargeIcon(avatarBitmap ?: createFallbackAvatar(personaName))
            .setContentTitle(personaName)
            .setContentText(message)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)  // 锁屏可见
            .setContentIntent(pendingIntent)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setDefaults(NotificationCompat.DEFAULT_ALL)  // 声音、震动、呼吸灯

        // 多条消息时使用 InboxStyle 折叠
        if (summaryLines.isNotEmpty()) {
            val inboxStyle = NotificationCompat.InboxStyle()
            summaryLines.take(5).forEach { inboxStyle.addLine(it) }
            if (summaryLines.size > 5) {
                inboxStyle.setSummaryText("还有 ${summaryLines.size - 5} 条消息")
            }
            inboxStyle.setBigContentTitle("$personaName (${summaryLines.size} 条新消息)")
            builder.setStyle(inboxStyle)
        }

        try {
            NotificationManagerCompat.from(context).notify(notificationId, builder.build())
        } catch (e: SecurityException) {
            // 权限被拒绝，静默忽略
        }
    }

    /**
     * 清除某个角色的所有通知
     */
    fun cancelPersonaNotifications(personaId: Int) {
        val notificationId = personaNotificationIds[personaId] ?: return
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.cancel(notificationId)
    }

    /**
     * 清除所有通知
     */
    fun cancelAll() {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.cancelAll()
    }

    private fun createFallbackAvatar(personaName: String): Bitmap {
        val size = 128
        val bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        val backgroundPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(123, 82, 232)
        }
        canvas.drawCircle(size / 2f, size / 2f, size / 2f, backgroundPaint)

        val label = personaName.trim().take(1).ifBlank { "AI" }
        val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = 58f
            textAlign = Paint.Align.CENTER
        }
        val baseline = size / 2f - (textPaint.ascent() + textPaint.descent()) / 2f
        canvas.drawText(label, size / 2f, baseline, textPaint)
        return bitmap
    }
}

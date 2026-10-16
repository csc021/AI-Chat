package com.aichat.app.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(
    entities = [
        LocalSessionEntity::class,
        LocalMessageEntity::class
    ],
    version = 2,
    exportSchema = false
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun chatDao(): ChatDao

    companion object {
        @Volatile private var instance: AppDatabase? = null

        fun get(context: Context): AppDatabase {
            return instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "ai_chat_cache.db"
                ).addMigrations(MIGRATION_1_2).build().also { instance = it }
            }
        }

        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE local_messages ADD COLUMN replyToClientMessageId TEXT")
                db.execSQL("ALTER TABLE local_messages ADD COLUMN requestId TEXT")
                db.execSQL("ALTER TABLE local_messages ADD COLUMN replyStatus TEXT")
                db.execSQL("ALTER TABLE local_messages ADD COLUMN replyErrorCode TEXT")
                db.execSQL("ALTER TABLE local_messages ADD COLUMN replyErrorMessage TEXT")
                db.execSQL("CREATE INDEX IF NOT EXISTS index_local_messages_replyToClientMessageId ON local_messages(replyToClientMessageId)")
            }
        }
    }
}

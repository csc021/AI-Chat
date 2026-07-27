package com.aichat.app.di

import android.content.Context
import coil.ImageLoader
import coil.imageLoader
import com.aichat.app.chat.ChatWebSocketClient
import com.aichat.app.data.chat.local.ChatPreferenceStore
import com.aichat.app.data.chat.repository.ChatRepository
import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.local.AppDatabase
import com.aichat.app.data.local.ChatDao
import com.aichat.app.data.repository.PersonaRepository
import com.aichat.app.data.repository.AuthRepository
import com.aichat.app.data.repository.MemoryRepository
import com.aichat.app.data.repository.SystemRepository
import com.aichat.app.data.repository.TokenManager
import com.aichat.app.data.repository.UpdateRepository
import com.aichat.app.data.repository.UserRepository
import com.aichat.app.data.session.SessionManager
import com.aichat.app.domain.chat.usecase.SendMessageUseCase
import com.aichat.app.core.security.ApiKeyStore
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob

@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides @Singleton
    fun provideTokenManager(@ApplicationContext context: Context) = TokenManager(context)

    @Provides @Singleton
    fun provideApiKeyStore(@ApplicationContext context: Context) = ApiKeyStore(context)

    @Provides @Singleton
    fun provideChatPreferences(@ApplicationContext context: Context) = ChatPreferenceStore(context)

    @Provides @Singleton
    fun provideChatDao(@ApplicationContext context: Context): ChatDao = AppDatabase.get(context).chatDao()

    @Provides @Singleton
    fun provideChatRepository(): ChatRepository = ChatRepository()

    @Provides @Singleton
    fun providePersonaRepository(): PersonaRepository = PersonaRepository()

    @Provides @Singleton
    fun provideAuthRepository(): AuthRepository = AuthRepository()

    @Provides @Singleton
    fun provideMemoryRepository(): MemoryRepository = MemoryRepository()

    @Provides @Singleton
    fun provideSystemRepository(): SystemRepository = SystemRepository()

    @Provides @Singleton
    fun provideUpdateRepository(): UpdateRepository = UpdateRepository()

    @Provides @Singleton
    fun provideUserRepository(): UserRepository = UserRepository()

    @Provides @Singleton
    fun provideImageLoader(@ApplicationContext context: Context): ImageLoader = context.imageLoader

    @Provides @Singleton
    fun provideApplicationScope(): CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    @Provides @Singleton
    fun provideChatWebSocketClient(scope: CoroutineScope): ChatWebSocketClient =
        ChatWebSocketClient(
            scope = scope,
            tokenProvider = SessionManager::getAccessTokenSync,
            tokenRefresher = com.aichat.app.data.api.RetrofitClient::refreshAccessTokenBlocking,
        )

    @Provides
    fun provideSendMessageUseCase(repository: IChatRepository, dao: ChatDao) =
        SendMessageUseCase(repository, dao)
}

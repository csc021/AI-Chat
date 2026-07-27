package com.aichat.app.di

import com.aichat.app.data.chat.repository.ChatRepository
import com.aichat.app.data.chat.repository.IChatRepository
import com.aichat.app.data.repository.AuthRepository
import com.aichat.app.data.repository.IAuthRepository
import com.aichat.app.data.repository.IMemoryRepository
import com.aichat.app.data.repository.IPersonaRepository
import com.aichat.app.data.repository.ISystemRepository
import com.aichat.app.data.repository.IUpdateRepository
import com.aichat.app.data.repository.IUserRepository
import com.aichat.app.data.repository.MemoryRepository
import com.aichat.app.data.repository.PersonaRepository
import com.aichat.app.data.repository.SystemRepository
import com.aichat.app.data.repository.UpdateRepository
import com.aichat.app.data.repository.UserRepository
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

/**
 * Abstract @Binds module for repository interface-to-implementation bindings.
 *
 * Works alongside AppModule's @Provides methods: Hilt resolves @Inject
 * constructors or @Provides-created instances as the implementation source
 * and @Binds maps them to their interface types.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class RepositoryBindingsModule {

    @Binds @Singleton
    abstract fun bindChatRepository(impl: ChatRepository): IChatRepository

    @Binds @Singleton
    abstract fun bindPersonaRepository(impl: PersonaRepository): IPersonaRepository

    @Binds @Singleton
    abstract fun bindAuthRepository(impl: AuthRepository): IAuthRepository

    @Binds @Singleton
    abstract fun bindUserRepository(impl: UserRepository): IUserRepository

    @Binds @Singleton
    abstract fun bindMemoryRepository(impl: MemoryRepository): IMemoryRepository

    @Binds @Singleton
    abstract fun bindSystemRepository(impl: SystemRepository): ISystemRepository

    @Binds @Singleton
    abstract fun bindUpdateRepository(impl: UpdateRepository): IUpdateRepository
}

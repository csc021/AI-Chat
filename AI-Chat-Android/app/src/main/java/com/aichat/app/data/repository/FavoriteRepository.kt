package com.aichat.app.data.repository

import com.aichat.app.data.model.FavoriteCreateRequest
import com.aichat.app.data.model.FavoriteItem
import retrofit2.Response

class FavoriteRepository : BaseRepository() {
    suspend fun createFavorite(request: FavoriteCreateRequest): Result<FavoriteItem> {
        return apiCall { api.createFavorite(request) }
    }

    suspend fun getFavorites(page: Int = 1, size: Int = 50): Result<List<FavoriteItem>> {
        return apiCall { api.getFavorites(page, size) }
    }

    suspend fun searchFavorites(keyword: String): Result<List<FavoriteItem>> {
        return apiCall { api.searchFavorites(keyword) }
    }

    suspend fun deleteFavorite(id: Int): Result<Unit> {
        return apiCall {
            val response = api.deleteFavorite(id)
            if (response.isSuccessful) Response.success(Unit)
            else Response.error(response.code(), response.errorBody()!!)
        }
    }
}

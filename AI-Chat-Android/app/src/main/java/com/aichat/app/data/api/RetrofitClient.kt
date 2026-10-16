package com.aichat.app.data.api

import android.content.Context
import android.util.Log
import com.aichat.app.BuildConfig
import com.aichat.app.core.network.BackendUrlResolver
import com.aichat.app.data.session.SessionManager
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import org.json.JSONObject
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object RetrofitClient {

    private const val TAG = "SessionChain"
    private val refreshLock = Any()

    // Session expired callback — triggered when API returns 401
    var onSessionExpired: (() -> Unit)? = null

    fun init(context: Context) {
        SessionManager.initialize(context)
    }

    fun setToken(newToken: String?) {
        if (newToken.isNullOrBlank()) {
            SessionManager.clear()
        } else {
            SessionManager.saveAccessToken(newToken)
        }
    }

    fun getToken(): String? = SessionManager.getAccessTokenSync()

    private val okHttpClient: OkHttpClient by lazy {
        val logging = HttpLoggingInterceptor().apply {
            redactHeader("Authorization")
            redactHeader("Cookie")
            level = if (BuildConfig.DEBUG)
                HttpLoggingInterceptor.Level.BASIC
            else
                HttpLoggingInterceptor.Level.NONE
        }

        OkHttpClient.Builder()
            .addInterceptor(logging)
            .addInterceptor { chain ->
                val original = chain.request()
                val requestBuilder = chain.request().newBuilder()
                    .addHeader("Accept", "application/json")
                val accessToken = SessionManager.getAccessTokenSync()
                Log.d(TAG, "http request path=${original.url.encodedPath} hasAuthHeader=${!accessToken.isNullOrBlank()}")
                accessToken?.let {
                    requestBuilder.addHeader("Authorization", "Bearer $it")
                }
                val response = chain.proceed(requestBuilder.build())

                if (response.code == 401 && shouldRefresh(original.url.encodedPath)) {
                    response.close()
                    val refreshed = refreshAccessTokenBlocking()
                    if (refreshed != null) {
                        Log.d(TAG, "http refresh ok retry path=${original.url.encodedPath}")
                        val retry = original.newBuilder()
                            .header("Accept", "application/json")
                            .header("Authorization", "Bearer $refreshed")
                            .build()
                        return@addInterceptor chain.proceed(retry)
                    }
                    Log.d(TAG, "http refresh failed path=${original.url.encodedPath}")
                    SessionManager.clear()
                    onSessionExpired?.invoke()
                    val unauthenticated = original.newBuilder()
                        .header("Accept", "application/json")
                        .build()
                    return@addInterceptor chain.proceed(unauthenticated)
                }

                response
            }
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(120, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .pingInterval(30, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }

    private val refreshHttpClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    val apiService: ApiService by lazy {
        Retrofit.Builder()
            .baseUrl("${BuildConfig.BASE_URL.trimEnd('/')}/api/v1/")
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApiService::class.java)
    }

    private fun shouldRefresh(path: String): Boolean {
        return !path.endsWith("/auth/login") &&
            !path.endsWith("/auth/register") &&
            !path.endsWith("/auth/refresh")
    }

    fun refreshAccessTokenBlocking(): String? = synchronized(refreshLock) {
        val refresh = SessionManager.getRefreshTokenSync().takeUnless { it.isNullOrBlank() } ?: return@synchronized null
        return@synchronized try {
            val body = JSONObject()
                .put("refresh_token", refresh)
                .toString()
                .toRequestBody("application/json".toMediaType())
            val request = Request.Builder()
                .url(requireNotNull(BackendUrlResolver.resolve("/api/v1/auth/refresh")))
                .post(body)
                .header("Accept", "application/json")
                .build()
            refreshHttpClient.newCall(request).execute().use { response ->
                Log.d(TAG, "refresh response code=${response.code}")
                if (!response.isSuccessful) return@use null
                val json = JSONObject(response.body?.string().orEmpty())
                val access = json.optString("access_token").takeIf { it.isNotBlank() } ?: return@use null
                val nextRefresh = json.optString("refresh_token").takeIf { it.isNotBlank() } ?: refresh
                SessionManager.saveAccessToken(access, nextRefresh)
                access
            }
        } catch (e: Exception) {
            Log.d(TAG, "refresh exception=${e.javaClass.simpleName}")
            null
        }
    }
}

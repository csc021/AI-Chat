# ═══════════════════════════════════════════════════════════════
# ProGuard / R8 Rules for AI Chat App
# ═══════════════════════════════════════════════════════════════

# ── General ──────────────────────────────────────────────────
-keepattributes Signature
-keepattributes *Annotation*
-keepattributes EnclosingMethod
-keepattributes SourceFile,LineNumberTable
-keepattributes RuntimeVisibleAnnotations,RuntimeInvisibleAnnotations

# ── Data Model Classes (com.aichat.app.data.model) ───────────
-keep class com.aichat.app.data.model.** { *; }
-keepclassmembers class com.aichat.app.data.model.** { *; }

# ── Gson / @SerializedName ───────────────────────────────────
-keep class com.google.gson.** { *; }
-keepclassmembers class * {
    @com.google.gson.annotations.SerializedName <fields>;
}
-keepclassmembers class * {
    @com.google.gson.annotations.Expose <fields>;
}
# Prevent Gson from stripping type adapters
-keep class com.google.gson.reflect.TypeToken
-keep class * extends com.google.gson.reflect.TypeToken
-keep class com.google.gson.internal.** { *; }
-dontwarn com.google.gson.**

# ── Retrofit ─────────────────────────────────────────────────
-keep class retrofit2.** { *; }
-keep interface retrofit2.** { *; }
-keepclassmembers class retrofit2.** { *; }
-keepattributes RuntimeVisibleParameterAnnotations
-dontwarn retrofit2.**
-keep class com.squareup.retrofit2.** { *; }
# Keep Retrofit service interfaces
-keep interface com.aichat.app.data.api.** { *; }

# ── OkHttp / Okio ────────────────────────────────────────────
-keep class okhttp3.** { *; }
-keep interface okhttp3.** { *; }
-keep class okio.** { *; }
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn okio.**

# ── Coil (Image Loading) ─────────────────────────────────────
-keep class coil.** { *; }
-dontwarn coil.**

# ── Room Entities ────────────────────────────────────────────
-keep class com.aichat.app.data.local.** { *; }
-keepclassmembers class * {
    @androidx.room.* <fields>;
    @androidx.room.* <methods>;
}
-keep @androidx.room.Entity class * { *; }
-keep @androidx.room.Dao interface * { *; }
-keep class * extends androidx.room.RoomDatabase { *; }
-keepclassmembers class * {
    @androidx.room.Entity <init>(...);
}

# ── Kotlin Coroutines ────────────────────────────────────────
-keepnames class kotlinx.coroutines.internal.MainDispatcherFactory {}
-keepnames class kotlinx.coroutines.CoroutineExceptionHandler {}
-keepclassmembers class kotlinx.coroutines.** {
    volatile <fields>;
}

# ── Kotlin Serialization ─────────────────────────────────────
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep class kotlinx.serialization.** { *; }

# ── Compose Runtime ──────────────────────────────────────────
-keep class androidx.compose.runtime.** { *; }
-dontwarn androidx.compose.**
# Keep Composable functions
-keepclassmembers class * {
    @androidx.compose.runtime.Composable <methods>;
}

# ── Hilt / Dagger ────────────────────────────────────────────
-keep class dagger.hilt.** { *; }
-keep class javax.inject.** { *; }
-keep @dagger.Module class * { *; }
-keep @dagger.hilt.InstallIn class * { *; }
-keep @javax.inject.Singleton class * { *; }
-keep class com.aichat.app.di.** { *; }
# Hilt generated classes
-keep class * extends dagger.hilt.android.internal.managers.ViewComponentManager$FragmentContextWrapper { *; }
-keep class dagger.hilt.android.internal.managers.ViewComponentManager$FragmentContextWrapper { *; }
-keepclassmembers class com.aichat.app.*_HiltComponents { *; }
-keep class com.aichat.app.**_HiltModules { *; }
-keep class *_Factory { *; }
-keep class *_HiltModules { *; }
-keep class *_MembersInjector { *; }
-dontwarn dagger.hilt.**

# ── Sentry SDK ───────────────────────────────────────────────
-keep class io.sentry.** { *; }
-dontwarn io.sentry.**
# Keep Sentry integration classes
-keep class io.sentry.android.** { *; }
-keep class io.sentry.android.core.** { *; }

# ── WebSocket Classes ────────────────────────────────────────
-keep class com.aichat.app.chat.** { *; }
-keep class org.java_websocket.** { *; }
-dontwarn org.java_websocket.**
-keep class com.aichat.app.chat.ChatWebSocketClient { *; }
-keep class com.aichat.app.chat.ChatWsEvent { *; }

# ── Timber ───────────────────────────────────────────────────
-keep class timber.log.** { *; }
-dontwarn timber.log.**

# ── Kotlin ───────────────────────────────────────────────────
-keep class kotlin.Metadata { *; }
-keep class kotlin.** { *; }
-keepclassmembers class **.WhenMappings {
    <fields>;
}
-keepclassmembers class kotlin.Metadata {
    public <methods>;
}
-dontwarn kotlin.reflect.**

# ── Reflection ───────────────────────────────────────────────
-keepclassmembers class * {
    *** Companion;
}
-keep class kotlin.reflect.** { *; }

# ── DataStore ────────────────────────────────────────────────
-keep class androidx.datastore.** { *; }
-dontwarn androidx.datastore.**

# ── LeakCanary (debug only but keep for safety) ──────────────
-dontwarn leakcanary.**

# ── Tink / Android Security Crypto ────────────────────────────
-dontwarn com.google.errorprone.annotations.**
-dontwarn com.google.crypto.tink.**

# ── Remove logging in release ────────────────────────────────
-assumenosideeffects class timber.log.Timber {
    public static void v(...);
    public static void d(...);
    public static void i(...);
}

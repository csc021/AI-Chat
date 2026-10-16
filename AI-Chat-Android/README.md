# 镜 (Jing) · AI 人格聊天 · Android 客户端

> 一个以「人格化 AI 角色」为核心的聊天应用客户端。使用 Kotlin 与 Jetpack Compose 构建，通过 REST + WebSocket 与 [AI-Chat-backend](../AI-Chat-backend) 通信，支持多角色对话、流式回复、长期记忆与多模态消息。

---

## 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [技术栈](#技术栈)
- [环境要求](#环境要求)
- [后端地址配置](#后端地址配置)
- [构建与运行](#构建与运行)
- [项目结构](#项目结构)
- [架构说明](#架构说明)
- [持续集成](#持续集成)
- [安全须知](#安全须知)

---

## 项目简介

「镜」是一个 AI 人格聊天应用，本仓库是其 **Android 客户端**。

与常见「一问一答」的聊天机器人不同，它把**角色（Persona）** 作为一等公民：每个角色拥有分层的人格设定，聊天时由后端提示词引擎组装上下文，让回复保持稳定人设而不跳戏。客户端负责交互与呈现——角色选择、流式对话渲染、记忆管理、媒体收发、以及账号体系。

配套服务端见 `AI-Chat-backend`（FastAPI + PostgreSQL + Redis）。

---

## 功能特性

### 账号与鉴权
- 注册、登录、忘记密码
- JWT 双令牌（access + refresh）自动刷新
- 令牌与敏感设置使用 `DataStore` + `security-crypto` 加密存储
- 个人中心：资料编辑、头像上传、余额、反馈、清空聊天、注销账号

### 角色（Persona）
- 内置预设角色列表
- 自定义角色的创建、编辑、删除
- 角色设定文件上传导入

### 聊天
- **WebSocket 流式对话**，打字机式增量渲染
- 会话历史列表与详情，本地 Room 缓存
- 文本 / 图片 / 语音 / 视频消息
- 消息转写与 AI 辅助输入
- 输入栏能力：表情面板、语音面板、更多面板、键盘避让

### 记忆与收藏
- 长期记忆的查看、新增、编辑、删除与摘要
- 收藏消息，支持搜索

### 其他
- **API 设置**：用户可自填第三方 OpenAI 兼容端点与密钥（运行时加密存储，不硬编码）
- **在线升级**：检查新版本并提示更新
- **可观测性**：Sentry 崩溃上报、Timber 日志、帧率监控

---

## 技术栈

| 方面 | 选型 |
|---|---|
| 语言 | Kotlin |
| UI | Jetpack Compose（BOM 2024.06.00）+ Material 3 |
| 导航 | Navigation Compose 2.7.6 |
| 依赖注入 | Hilt 2.51.1 |
| 网络 | Retrofit 2.9.0 + OkHttp 4.12.0 + Gson 2.10.1 |
| 实时通信 | OkHttp WebSocket |
| 本地存储 | Room 2.6.1、DataStore Preferences 1.0.0、security-crypto |
| 图片加载 | Coil 2.5.0 |
| 异步 | Kotlin Coroutines 1.7.3 |
| 诊断 | Timber 5.0.1、Sentry Android 7.14.0 |
| 构建 | Gradle Kotlin DSL（KTS） |
| 质量 | Android Lint、Detekt |
| 测试 | JUnit 4、MockK、MockWebServer、Hilt Testing、Compose UI Test |

---

## 环境要求

- **JDK 17**（`compileOptions` / `kotlinOptions` 均为 17）
- **Android SDK 34**（`compileSdk = 34`、`targetSdk = 34`、`minSdk = 26`）
- Android Studio（推荐最新稳定版）或命令行 Gradle

> 请勿在 `gradle.properties` 中提交本机专属的 `org.gradle.java.home` 等路径；如需指定 JDK，请写在 `~/.gradle/gradle.properties` 或用命令行 `-D` 参数。

---

## 后端地址配置

后端基址在**构建时**注入，并由 `BuildConfig.BASE_URL` / `BuildConfig.WS_URL` 提供给 `BackendUrlResolver` 使用。

优先级从左到右：

1. Gradle 属性：`-PBACKEND_BASE_URL=https://chat.example.com/`
2. 环境变量：`BACKEND_BASE_URL=https://chat.example.com/`
3. 默认值：`http://10.0.2.2:8000/` —— Android 模拟器访问**宿主机**回环的约定地址，便于本地联调

```bash
# 指向真实后端
./gradlew assembleDebug -PBACKEND_BASE_URL=https://chat.example.com/
```

### 明文 HTTP 限制

构建脚本内置了两道约束（见 `app/build.gradle.kts`）：

- **release 构建强制 HTTPS**：`require(!buildingRelease || scheme == "https")`，否则构建直接失败
- **cleartext 流量按构建类型开关**：`debug` 允许明文，`release` 的 `usesCleartextTraffic` 为 `false`

因此真机调试请使用局域网地址配合 `debug` 构建；上线必须使用 HTTPS 域名。

> 出于安全考虑，仓库中**不应**硬编码任何真实的服务器 IP 或域名。

---

## 构建与运行

```bash
# 克隆
git clone https://github.com/csc021/AI-Chat-Android.git
cd AI-Chat-Android

# 调试构建
./gradlew assembleDebug          # Windows: gradlew.bat assembleDebug

# 安装到已连接的设备 / 模拟器
./gradlew installDebug

# 单元测试
./gradlew testDebugUnitTest

# Android Lint 与静态检查
./gradlew lintDebug
./gradlew detekt
```

若需要签名发布包，请通过环境变量提供密钥信息（见下方 CI 说明），**不要**把 keystore 或密码提交进仓库。

---

## 项目结构

```
AI-Chat-Android/
├── app/
│   ├── build.gradle.kts            # 模块构建配置与后端地址注入
│   └── src/
│       ├── main/java/com/aichat/app/
│       │   ├── JingApplication.kt      # Application 入口（Hilt、Sentry、Timber）
│       │   ├── MainActivity.kt
│       │   ├── chat/                   # WebSocket 客户端与事件模型
│       │   ├── core/
│       │   │   ├── network/            # BackendUrlResolver（相对/绝对地址解析）
│       │   │   └── security/           # ApiKeyStore（加密存储用户密钥）
│       │   ├── data/
│       │   │   ├── api/                # ApiService、RetrofitClient
│       │   │   ├── local/              # Room：AppDatabase、Dao、实体
│       │   │   ├── model/              # 网络 DTO（auth/chat/memory/persona）
│       │   │   ├── repository/         # 仓储层（接口 I* + 实现）
│       │   │   ├── session/            # SessionManager
│       │   │   └── chat/local/         # ChatPreferenceStore
│       │   ├── di/                     # Hilt 模块
│       │   ├── domain/chat/            # 用例层与领域模型
│       │   ├── monitoring/             # 遥测与帧率监控
│       │   ├── navigation/             # NavGraph
│       │   ├── notification/           # 通知
│       │   ├── ui/                     # screen / input / theme
│       │   ├── update/                 # 在线升级
│       │   └── viewmodel/              # 各屏 ViewModel 与协调器
│       ├── test/                       # 单元测试
│       └── androidTest/                # 仪器测试
├── .github/workflows/android.yml   # CI：Lint → 单测 → 构建 release APK
├── build.gradle.kts
├── settings.gradle.kts
└── gradle.properties
```

### 主要界面

登录 / 注册 / 忘记密码、角色列表、聊天、聊天历史、记忆管理、收藏、API 设置、上传、个人中心、关于。

---

## 架构说明

采用 **MVVM + 分层** 组织，配合 Hilt 做依赖注入：

- **UI 层**（`ui/` + `viewmodel/`）：Compose 声明式界面，ViewModel 持有状态并调用用例；`ChatViewModel` 拆分出 `ChatMessageCoordinator` / `ChatSessionCoordinator` / `ChatMediaCoordinator` 以控制复杂度
- **领域层**（`domain/`）：`SendMessageUseCase`、`ChatSessionUseCase`、`ChatMediaUseCase` 等承载业务规则；`ChatRequestTracker` 跟踪进行中的请求
- **数据层**（`data/`）：仓储接口（`I*Repository`）对上层抽象，实现类组合 `ApiService`（Retrofit）与 Room 本地缓存；`TokenManager` / `SessionManager` 管理登录态
- **基础设施**：`core/network/BackendUrlResolver` 统一解析后端相对地址，`core/security/ApiKeyStore` 加密保存用户自填密钥

### 消息链路

```
Compose UI ──► ViewModel ──► UseCase ──► Repository ──► Retrofit (REST)
                                                │
                                                └──► ChatWebSocketClient ──► WS 增量事件
                                                          │
                                        ChatWsEvent ──► 状态更新 ──► 重组渲染
```

---

## 持续集成

`.github/workflows/android.yml` 定义了三段式流水线：

| 阶段 | 内容 |
|---|---|
| **lint** | Detekt（`--continue`，不阻断）+ `lintDebug`，上传报告产物 |
| **test** | `testDebugUnitTest --continue`，上传测试报告 |
| **build** | `needs: [lint, test]`，构建 release APK 并上传产物 |

发布相关凭据**全部通过 GitHub Actions Secrets 注入**，仓库内不含任何明文：

`KEYSTORE_BASE64`、`KEYSTORE_PATH`、`KEYSTORE_PASSWORD`、`KEY_ALIAS`、`KEY_PASSWORD`、`SENTRY_DSN`、`BACKEND_BASE_URL`

若相应 secret 未配置，构建会回退到安全的占位值（如 `https://api.example.com/`）。

---

## 安全须知

1. **不要硬编码服务器地址**。后端基址一律通过 `BACKEND_BASE_URL` 注入；仓库默认值仅为模拟器本地回环。
2. **不要提交密钥**。签名密钥、Sentry DSN、后端地址等只走 CI Secrets；`.gitignore` 已排除 `local.properties`、`build/`、`*.apk`、`*.aab`。
3. **release 必须 HTTPS**。构建脚本会强制校验，`usesCleartextTraffic` 在 release 下为 `false`。
4. **用户自填的第三方 API Key** 属于敏感数据，通过 `security-crypto` 加密存储，不要落盘为明文。
5. 若历史提交中曾出现真实服务器地址或个人信息，**改写历史无法撤回已被抓取的内容**，应同时更换相关凭据与地址。

---

## 许可

Copyright © 本软件开发者。保留所有权利。

本软件及其相关技术（包括但不限于源代码、UI 设计、图标、Logo、算法模型选择与参数配置方案、Prompt 提示词工程设计等）的知识产权归开发者所有，受《中华人民共和国著作权法》等相关法律保护。未经书面许可，不得复制、修改、传播、反向工程、出售或用于任何商业目的。

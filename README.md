# 镜 (Jing) · AI 人格聊天

> 一个以「人格化 AI 角色」为核心的聊天应用。本仓库是**单仓库（monorepo）**，同时包含服务端与 Android 客户端。

与常见「一问一答」的聊天机器人不同，「镜」把**角色（Persona）** 作为一等公民：每个角色拥有一套分层的人格设定（硬性行为规则、身份背景、说话风格、记忆偏好），聊天时由服务端提示词引擎组装上下文，让模型的回复保持稳定、不跳戏的人设。

---

## 目录结构

```
.
├── AI-Chat-backend/     # 服务端：FastAPI + PostgreSQL + Redis
│   ├── app/             # 应用代码（routers / services / llm / chat / domain …）
│   ├── alembic/         # 数据库迁移
│   ├── deploy.sh        # 一键部署脚本
│   ├── docker-compose.yml
│   └── README.md        # ← 服务端详细说明
└── AI-Chat-Android/     # 客户端：Kotlin + Jetpack Compose
    ├── app/             # 应用模块（data / domain / ui / di）
    ├── .github/workflows/android.yml
    └── README.md        # ← 客户端详细说明
```

两个子项目各自拥有**完整的提交历史**与**独立的详细文档**，请按需查阅：

- 服务端：[`AI-Chat-backend/README.md`](AI-Chat-backend/README.md)
- 客户端：[`AI-Chat-Android/README.md`](AI-Chat-Android/README.md)

---

## 两个子项目

### 1. AI-Chat-backend — 服务端

基于 FastAPI 的 AI 对话后端，负责账号体系、角色管理、会话与消息、AI 推理调度、长期记忆、主动消息推送、多模态媒体处理与合规流程。

**核心特性**

- **持久化对话任务队列**：Redis Streams 消费者组、可见性超时、死信队列、孤儿任务恢复、`processing_token` CAS 状态机、入队凭据的短期加密信封
- **多模型提供商**：智谱 GLM（默认）、DeepSeek、通义千问、OpenAI，以及任意 OpenAI 兼容的自定义端点；支持视觉/语音自动回退
- **WebSocket 流式对话**：打字机式增量输出，与主动消息共用通道
- **长期记忆**：记忆事件、向量记忆（JSONB）、亲和度加权召回、会话摘要
- **多模态**：图片 / 音频 / 视频上传与严格校验链、ASR 转写、TTS 合成、图片生成
- **合规**：服务协议与隐私政策版本化、同意记录、投诉流程、深度合成内容标识
- **运行时安全**：生产配置守卫、多维度限流、请求追踪、出站 SSRF 防护

**技术栈**：FastAPI · Uvicorn · SQLAlchemy 2.0 · PostgreSQL 15 · Redis 7 · Alembic · openai SDK · Pillow · pytest

### 2. AI-Chat-Android — 客户端

使用 Kotlin 与 Jetpack Compose 构建的 Android 应用，通过 REST + WebSocket 与服务端通信。

**核心特性**

- 账号：注册、登录、忘记密码、JWT 双令牌自动刷新
- 角色：内置预设角色、自定义角色、角色设定文件导入
- 聊天：WebSocket 流式渲染、历史会话、本地 Room 缓存、图片/语音/视频消息、AI 辅助输入
- 记忆与收藏：长期记忆管理、收藏与搜索
- API 设置：用户可自填第三方 OpenAI 兼容端点与密钥（加密存储）
- 在线升级、Sentry 崩溃上报、帧率监控

**技术栈**：Kotlin · Jetpack Compose (Material 3) · Navigation Compose · Hilt · Retrofit/OkHttp · Room · DataStore · Coil · Coroutines · Sentry

---

## 整体架构

```
┌──────────────────────┐        REST + WebSocket        ┌──────────────────────┐
│  AI-Chat-Android     │ ─────────────────────────────► │  AI-Chat-backend     │
│  Kotlin / Compose    │ ◄───────────────────────────── │  FastAPI             │
└──────────────────────┘       流式增量 / 主动消息        └──────────┬───────────┘
                                                                    │
                                          ┌─────────────────────────┼─────────────────────────┐
                                          ▼                         ▼                         ▼
                                   PostgreSQL 15               Redis 7               LLM 提供商
                                   （业务数据）          （队列/限流/连接）      智谱·DeepSeek·通义·OpenAI
```

服务端把 AI 回复设计为**入队 → 消费 → 推送**：HTTP 请求入队即返回，由 Redis Streams 上的 Worker 并发消费，结果通过 WebSocket 推给客户端，避免长耗时推理阻塞请求。

---

## 端到端跑起来

### 第 1 步：启动服务端

```bash
cd AI-Chat-backend
cp .env.example .env
# 编辑 .env：至少填写数据库/Redis 密码、SECRET_KEY 与一个 LLM 提供商密钥
docker compose up -d
curl http://127.0.0.1:8000/health
```

详细说明（含裸机 systemd 部署、Nginx 反向代理、环境变量清单）见 [`AI-Chat-backend/README.md`](AI-Chat-backend/README.md)。

### 第 2 步：构建客户端

```bash
cd AI-Chat-Android
./gradlew assembleDebug -PBACKEND_BASE_URL=http://10.0.2.2:8000/
./gradlew installDebug
```

`10.0.2.2` 是 Android 模拟器访问**宿主机**回环的约定地址。真机调试请改用局域网地址；**release 构建强制 HTTPS**。

详细说明见 [`AI-Chat-Android/README.md`](AI-Chat-Android/README.md)。

---

## 环境要求

| 组件 | 版本 |
|---|---|
| Python | 3.11+（服务端） |
| PostgreSQL | 15 |
| Redis | 7 |
| JDK | 17（客户端构建） |
| Android SDK | compileSdk / targetSdk 34，minSdk 26 |
| Docker | 可选，用于服务端一键部署 |

---

## 安全须知

1. **不要提交 `.env`**。本仓库的 `.gitignore` 已排除 `.env` 与 `.env.*`（仅放行 `.env.example`），`.dockerignore` 排除 `.env*`，避免密钥被打进镜像。
2. **不要硬编码服务器地址与密钥**。服务端密钥走环境变量；客户端后端地址通过 `BACKEND_BASE_URL` 注入，签名密钥与 Sentry DSN 走 CI Secrets。
3. **生产环境务必设置强随机密钥**：`SECRET_KEY`、`CHAT_CREDENTIAL_ENCRYPTION_KEY`、`CHAT_REQUEST_FINGERPRINT_KEY`、数据库与 Redis 密码。服务端启动时会校验，弱配置直接拒绝启动。
4. **保持出站限制开启**：`ALLOW_INSECURE_CUSTOM_API_ENDPOINTS=false`、`ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS=false`，防止自定义模型端点被用于 SSRF。
5. **客户端 release 必须 HTTPS**：构建脚本会强制校验，且 release 下 `usesCleartextTraffic` 为 `false`。
6. 若历史提交中曾误提交凭证，**轮换密钥是唯一有效修复**——改写历史无法撤回已被抓取的内容。

---

## 许可

Copyright © 本软件开发者。保留所有权利。

本软件及其相关技术（包括但不限于源代码、UI 设计、图标、Logo、算法模型选择与参数配置方案、Prompt 提示词工程设计等）的知识产权归开发者所有，受《中华人民共和国著作权法》等相关法律保护。未经书面许可，不得复制、修改、传播、反向工程、出售或用于任何商业目的。

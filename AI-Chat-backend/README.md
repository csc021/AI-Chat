# 镜 (Jing) · AI 人格聊天后端

> 一个以「人格化 AI 角色」为核心的聊天后端服务。基于 FastAPI 构建，支持多模型提供商、可持久化的对话任务队列、WebSocket 流式输出、长期记忆、多模态输入输出，以及完整的账号与合规体系。

---

## 目录

- [项目简介](#项目简介)
- [核心特性](#核心特性)
- [技术栈](#技术栈)
- [目录结构](#目录结构)
- [快速开始](#快速开始)
- [环境变量](#环境变量)
- [API 一览](#api-一览)
- [数据模型](#数据模型)
- [架构要点](#架构要点)
- [部署](#部署)
- [测试](#测试)
- [安全须知](#安全须知)

---

## 项目简介

「镜」是一个 AI 人格聊天应用的后端。与传统「一问一答」的聊天机器人不同，它把**角色（Persona）** 作为一等公民：每个角色拥有一套分层的人格设定（硬性行为规则、身份背景、说话风格、记忆偏好），聊天时由提示词引擎组装上下文，让模型的回复保持稳定、不跳戏的人设。

后端负责：账号体系、角色管理、会话与消息、AI 推理调度、长期记忆、主动消息推送、多模态媒体处理、以及法律合规相关的协议与投诉流程。

配套客户端（Android）通过 REST + WebSocket 与之通信，并支持在线升级检查。

---

## 核心特性

### 🎭 人格化角色系统

- **7 个内置预设角色**（如「妈妈」等家庭/情感向角色），每个预设携带完整的分层人格数据
- **分层人格结构**：`layer0_hard_rules`（不可违背的行为红线）、`layer1_identity`（姓名、年龄、职业、城市、MBTI 等身份卡）等逐层细化
- **自定义角色**：用户可创建、编辑、删除自己的角色
- **角色文件解析**：支持上传文档导入角色设定（`app/parsers/persona_files.py`）
- **头像生成与上传**
- **提示词引擎**（`app/domain/prompt_engine.py`）按角色 + 记忆 + 场景组装最终 Prompt

### 🧠 长期记忆

- 记忆事件（`memory_events`）与向量记忆（`memory_embeddings`，JSONB 存储）
- 记忆亲和度（`user_persona_affinity`）影响记忆召回权重
- 会话摘要（`conversation_summaries`）对长对话自动压缩
- 到期提醒：记忆可设置提醒时间，由定时任务扫描并推送

### ⚡ 持久化对话任务队列

这是后端最核心的健壮性设计。AI 回复不是"同步等结果"，而是**入队 → 消费 → 推送**：

- 基于 **Redis Streams 消费者组**，支持多 Worker 并发消费
- **可见性超时 + 重试上限 + 死信队列**（DLQ），失败任务不丢失
- **孤儿任务恢复**：Worker 意外退出后，超时任务被重新认领
- **去重**（dedupe TTL）与**请求指纹**，防止重复发送产生重复计费
- **CAS 任务状态机**：以 `processing_token` 做乐观并发控制，过期 Worker 无法覆盖新 Worker 的结果
- **凭据信封加密**：入队的自定义 API Key 使用短期认证加密（`app/utils/credential_envelope.py`），队列中永不出现明文密钥

### 🔌 多模型提供商

所有提供商统一走 OpenAI 兼容接口，通过 openai SDK 调用：

| 提供商 | 默认模型 | 说明 |
|---|---|---|
| `zhipu`（智谱AI GLM） | `glm-4-flash` | 默认提供商 |
| `zhipu_multimodal` | `glm-4.6v` | 视觉/多模态 |
| `deepseek` | `deepseek-chat` | 备选 |
| `qwen`（阿里云通义千问） | `qwen-plus` | 备选 / 多模态 |
| `openai` | 可配置 | 备选 |
| `custom` | 用户自填 | 任意 OpenAI 兼容端点 |

- **视觉回退**：当前模型不支持图片时，自动调用多模态模型生成图片描述
- **语音回退**：当前模型不支持语音输入时，自动走 ASR 转写
- **连接池管理**（`app/managers/api_pool_manager.py`）复用客户端
- **并发闸门**：全局与单用户并发上限，超出则排队
- **出站安全校验**（`app/utils/network_security.py`）：自定义端点默认禁止 HTTP 与私网地址，防 SSRF

### 📡 WebSocket 流式对话

- 端点：`/ws/chat/{chat_session_id}`，`chat_session_id=0` 表示首条消息时新建会话
- 打字机式流式增量输出
- 心跳保活、单用户连接数上限、连接注册表（`connection_manager`）
- 主动消息（提醒、定时任务结果）通过同一通道推送

### 🎨 多模态媒体

- **图片 / 音频 / 视频上传**，严格的校验链：MIME 类型、解码后真实格式、容器探测（ffprobe）、像素与体积上限
- **ASR 语音识别**（`app/asr`）
- **TTS 语音合成**，支持音色列表与 Qwen Omni 返回的音频流（`app/tts`）
- **图片生成**（`app/image`）
- 媒体解析结果以 `media_analysis_*` 字段挂在消息上

### 👤 账号与用户体系

- JWT 双令牌（access + refresh），bcrypt 密码哈希
- 注册、登录、刷新、忘记密码、重置密码、修改密码
- **邮箱验证码**（SMTP，含发送频率限制与 TTL）
- 资料编辑、头像上传、余额与充值、反馈
- 账号注销、清空聊天记录

### 📜 合规与法律

- 用户服务协议与隐私政策**版本化**发布，记录用户同意（`user_agreements`）
- 投诉举报流程（`complaint_reports`）
- 依据《互联网信息服务深度合成管理规定》，AI 生成内容附带标识与水印说明
- 内容安全过滤与敏感检测（`app/domain/content_filter.py`、`sensitive_detector.py`）

### 🛡️ 运行时安全与可观测性

- **生产环境配置守卫**：启动时校验密钥长度与占位值，拒绝以弱配置启动
- **限流中间件**：全局、单用户、WebSocket 连接、聊天接口多维度限流
- **请求追踪**：`request_id` 贯穿日志，可通过 `/system/error-log/{request_id}` 查询
- **LLM 调用日志**：provider、model、token 用量、延迟落库

### 🔄 在线升级

- `/update/check` 按平台返回最新版本，客户端据此提示升级

---

## 技术栈

| 层次 | 选型 |
|---|---|
| Web 框架 | FastAPI + Uvicorn |
| ORM | SQLAlchemy 2.0 |
| 数据库 | PostgreSQL 15（生产）/ SQLite（本地开发） |
| 迁移 | Alembic（生产默认）+ 幂等 schema 修复 |
| 缓存 / 队列 | Redis 7（Streams 消费者组、限流、连接注册） |
| 模型调用 | openai SDK（所有提供商统一 OpenAI 兼容协议） |
| 认证 | python-jose (JWT) + passlib/bcrypt |
| 媒体处理 | Pillow、ffprobe、dashscope |
| 测试 | pytest + pytest-asyncio |
| 部署 | Docker Compose / systemd + Nginx + Certbot |

---

## 目录结构

```
AI-Chat-backend/
├── app/
│   ├── main.py              # FastAPI 应用入口：中间件、路由注册、启动钩子
│   ├── config.py            # 集中式环境变量读取
│   ├── database.py          # 引擎与会话
│   ├── logging_utils.py     # 结构化日志与 request_id
│   ├── actor/               # 内置预设角色（preset_1..7 + 汇总）
│   ├── asr/                 # 语音识别网关
│   ├── tts/                 # 语音合成网关与音色
│   ├── image/               # 图片生成网关
│   ├── chat/                # 任务状态机、队列载荷、指纹、回复清洗
│   ├── domain/              # 业务领域逻辑：提示词引擎、记忆亲和、内容过滤、
│   │                        #   敏感检测、贴纸、角色分析、助手动作
│   ├── infra/               # 基础设施：Redis 客户端、邮件、媒体、头像
│   ├── legacy/              # 旧版任务 Worker（兼容保留）
│   ├── llm/                 # 提供商注册表与调用网关
│   ├── managers/            # 连接管理、队列管理、Worker 管理、并发、任务扫描
│   ├── middleware/          # 限流中间件
│   ├── models/              # SQLAlchemy 模型
│   ├── parsers/             # 角色文件解析（docx 等）
│   ├── routers/             # 各业务路由
│   ├── schemas/             # Pydantic 请求/响应模型
│   ├── services/            # 应用服务层：聊天、上下文构建、记忆、摘要、定时任务
│   ├── utils/               # 认证、凭据信封、出站网络校验
│   └── db/migrations/       # 历史 SQL 迁移脚本（legacy）
├── alembic/                 # Alembic 迁移
├── static/                  # 静态资源（头像、聊天图片/音频/视频、贴纸）
├── tests/                   # 测试
├── deploy.sh                # 一键部署脚本（--init / --update / --ssl）
├── docker-compose.yml       # postgres + redis + backend
├── Dockerfile
├── jing-backend.service     # systemd 单元（裸机部署）
├── requirements.txt
└── .env.example             # 环境变量模板
```

---

## 快速开始

### 方式一：Docker Compose（推荐）

```bash
git clone <your-repo-url> AI-Chat-backend
cd AI-Chat-backend

# 1. 生成配置模板
cp .env.example .env
# 2. 编辑 .env，至少填写数据库/Redis 密码、SECRET_KEY 与一个 LLM 提供商密钥
#    （deploy.sh --init 也可自动生成随机密钥）

# 3. 构建并启动
docker compose up -d

# 4. 查看状态
docker compose ps
curl http://127.0.0.1:8000/health
```

### 方式二：本地开发

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# 本地可临时使用 SQLite 快速启动：DB_USE_ALEMBIC=false
# 生产环境必须使用 PostgreSQL + Alembic

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

交互式 API 文档：<http://127.0.0.1:8000/docs>

### 一键部署（Linux 服务器）

```bash
sudo DOMAIN_OR_IP=chat.example.com bash deploy.sh --init   # 首次部署
sudo bash deploy.sh --update                               # 更新（仅重建后端）
sudo DOMAIN_OR_IP=chat.example.com SSL_EMAIL=admin@example.com bash deploy.sh --ssl
```

`deploy.sh` 会自动安装 Docker/Nginx、用 `openssl rand` 生成随机密码与密钥、执行数据库迁移并配置反向代理。

---

## 环境变量

完整清单见 [`.env.example`](.env.example)。以下为关键分组：

| 分组 | 关键变量 | 说明 |
|---|---|---|
| 运行环境 | `APP_ENV` | 设为 `production` 时启用启动配置守卫 |
| 数据库 | `DATABASE_URL`、`POSTGRES_*` | 生产推荐 PostgreSQL |
| 迁移 | `DB_USE_ALEMBIC` | `true` 用 Alembic（推荐），`false` 用 `create_all` |
| Redis | `REDIS_URL`、`REDIS_PASSWORD`、`REDIS_ALLOW_MEMORY_FALLBACK` | 生产必须 `false` |
| JWT | `SECRET_KEY`、`ACCESS_TOKEN_EXPIRE_MINUTES` | 生产必须为强随机值 |
| 凭据加密 | `CHAT_CREDENTIAL_ENCRYPTION_KEY`、`CHAT_REQUEST_FINGERPRINT_KEY` | 独立随机密钥 |
| LLM | `DEFAULT_LLM_PROVIDER`、`ZHIPU_*`、`DEEPSEEK_*`、`QWEN_*`、`OPENAI_*` | 至少配置一个 |
| 多模态 | `LLM_MULTIMODAL_*`、`LLM_VISION_MODELS`、`LLM_AUDIO_MODELS` | 视觉/语音能力判断 |
| ASR / TTS | `ASR_*`、`TTS_*` | 留空则回退复用 Qwen / 多模态配置 |
| 队列 | `LLM_WORKER_COUNT`、`LLM_QUEUE_*` | 消费并发、可见性超时、重试、死信 |
| 限流 | `RATE_LIMIT_*`、`WS_*` | 多维度限流与 WebSocket 上限 |
| 媒体 | `MEDIA_MAX_*`、`MEDIA_FFPROBE_BINARY` | 体积、像素、时长上限 |
| 出站安全 | `ALLOW_INSECURE_CUSTOM_API_ENDPOINTS`、`ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS` | 生产必须 `false` |
| 邮件 | `SMTP_HOST`、`SMTP_PORT`、`SMTP_USER`、`SMTP_AUTH_CODE` | 验证码与通知 |

> ⚠️ `.env` 已被 `.gitignore` 排除（`.env.*` 亦被排除，仅放行 `.env.example`），**切勿提交真实配置**。

---

## API 一览

所有业务路由挂载在 `/api` 前缀下，另有根级 `/health` 与 WebSocket。

| 前缀 | 标签 | 主要端点 |
|---|---|---|
| `/auth` | 认证 | `register`、`login`、`refresh`、`forgot-password`、`reset-password` |
| `/user` | 用户 | `me`（GET/PUT）、`me/balance`、`me/recharge`、`me/password`、`me/avatar`、`me/feedback`、`me/chats`（DELETE）、`me`（DELETE） |
| `/personas` | 角色 | `presets`、`presets/{id}`、CRUD、`upload` |
| `/chat` | 聊天 | `send`、`pending/{session_id}`、`sessions`、`sessions/{id}`、`input-assist`、`messages/{id}/transfer/accept` |
| `/memory` | 记忆管理 | 按角色查询/新增/更新/删除、`{persona_id}/summary` |
| `/messages` | 主动消息 | `pending`、`pending/count`、`{id}/read`、`read-all`、`trigger` |
| `/media` | 媒体 | `voices`、`images`、`audio`、`videos`、`images/generate` |
| `/favorites` | 收藏 | 新增、列表、`search`、删除 |
| `/system` | 系统 | `api-status`、`ping`、`api-config`、`error-log/{request_id}` |
| `/update` | 在线升级 | `check` |
| `/legal` | 法律合规 | `terms`、`privacy`、`agree/{agreement_type}`、`agreements`、`complaint` |
| `/ws/chat/{chat_session_id}` | WebSocket | 流式对话（`?token=<JWT>`） |

认证方式：请求头 `Authorization: Bearer <access_token>`。

---

## 数据模型

| 表 | 用途 |
|---|---|
| `users` | 账号、密码哈希、余额、资料 |
| `personas` | 用户角色与人格数据 |
| `chat_sessions` | 会话 |
| `messages` | 消息（含任务状态、媒体、解析结果、错误、token 用量） |
| `favorites` | 收藏 |
| `memory_events` | 记忆事件 |
| `memory_embeddings` | 记忆向量与重要度 |
| `user_persona_affinity` | 用户-角色亲和度 |
| `conversation_summaries` | 会话摘要 |
| `active_messages` | 待推送的主动消息 |
| `scheduled_tasks` | 定时任务（提醒等） |
| `llm_request_logs` | LLM 调用日志 |
| `app_versions` | 客户端版本（在线升级） |
| `user_agreements` | 协议同意记录 |
| `complaint_reports` | 投诉举报 |

迁移：`alembic/versions/`（`001_initial_schema`、`002_durable_chat_jobs`）。应用启动时会执行迁移，并运行一批**幂等** schema 修复语句，兼容历史部署的字段漂移。

---

## 架构要点

### 一次聊天的完整链路

```
客户端 ──POST /chat/send──► 校验与限流
                              │
                              ├─ 请求指纹（幂等去重）
                              ├─ 凭据信封加密（自定义 Key）
                              └─ 写入 messages(status=queued) + 入 Redis Stream
                                       │
                     LLM Worker（消费者组，多并发）◄──┘
                              │
                              ├─ 组装上下文（角色 + 记忆 + 摘要 + 媒体解析）
                              ├─ 调用 LLM（可流式）
                              └─ CAS 更新任务状态 → 结果消息落库
                                       │
                              WebSocket 推送增量 ──► 客户端
```

### 关键设计

- **异步解耦**：入队即返回，客户端通过 WebSocket 接收结果，HTTP 请求不被长耗时推理阻塞
- **至少一次 + 幂等消费**：可见性超时保证失败可重试，`processing_token` 保证重试不产生重复副作用
- **优雅降级**：Redis 不可用时可选内存回退（仅限单进程开发，生产强制关闭）
- **分级能力探测**：模型是否支持视觉/音频按 `provider:model` 缓存判断，避免每次请求试探

---

## 部署

### Docker Compose

`docker-compose.yml` 中 PostgreSQL、Redis、后端容器**均只绑定到 `127.0.0.1`**，外部流量必须经 TLS 反向代理进入。

### 裸机（systemd）

参见 `jing-backend.service`：专用 `www-data` 用户、`ProtectSystem=strict`、`NoNewPrivileges`、`PrivateTmp`，`/opt/ai-chat-backend` 为工作目录，配置从 `/opt/ai-chat-backend/.env` 读取。

### 反向代理

Nginx 需自行配置（`deploy.sh` 会安装 Nginx；`--ssl` 通过 Certbot 申请 Let's Encrypt 证书）。注意转发 `Upgrade` / `Connection` 头以支持 WebSocket，并关闭 `proxy_buffering` 以支持流式输出。

---

## 测试

```bash
pytest tests -q
```

覆盖：聊天任务状态机与 CAS、幂等与请求指纹、队列恢复与死信、限流协议、网络出站安全、运行时安全配置、媒体上传校验与网关。

---

## 安全须知

1. **永远不要提交 `.env`**。仓库已配置 `.gitignore`（`.env`、`.env.*`，仅放行 `.env.example`）与 `.dockerignore`（`.env*`）双重防护。
2. **生产环境必须设置强随机密钥**：`SECRET_KEY`、`CHAT_CREDENTIAL_ENCRYPTION_KEY`、`CHAT_REQUEST_FINGERPRINT_KEY`、数据库与 Redis 密码。应用启动时会校验，弱配置会直接拒绝启动。
3. **保持出站限制开启**：`ALLOW_INSECURE_CUSTOM_API_ENDPOINTS=false`、`ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS=false`，防止自定义端点被用于 SSRF。
4. **`REDIS_ALLOW_MEMORY_FALLBACK=false`**：生产环境必须为 `false`，否则任务会随进程退出而丢失。
5. **用户自定义 API Key 加密存储**：队列载荷使用短期认证加密，不会以明文出现在 Redis 或日志中。
6. 若历史提交中曾误提交凭证，**轮换密钥是唯一有效修复**——改写历史无法撤回已被抓取的内容。

---

## 许可

Copyright © 本软件开发者。保留所有权利。

本软件及其相关技术（包括但不限于源代码、UI 设计、图标、Logo、算法模型选择与参数配置方案、Prompt 提示词工程设计等）的知识产权归开发者所有，受《中华人民共和国著作权法》等相关法律保护。未经书面许可，不得复制、修改、传播、反向工程、出售或用于任何商业目的。

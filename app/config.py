import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


SMTP_HOST = os.getenv("SMTP_HOST", "smtp.qq.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "support@ai-chat-app.example.com")
SMTP_AUTH_CODE = os.getenv("SMTP_AUTH_CODE", "")
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes"}

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "100"))

WS_HEARTBEAT_SECONDS = int(os.getenv("WS_HEARTBEAT_SECONDS", "30"))
WS_MAX_CONNECTIONS_PER_USER = int(os.getenv("WS_MAX_CONNECTIONS_PER_USER", "100"))

RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() in {"1", "true", "yes"}
RATE_LIMIT_GLOBAL_PER_MINUTE = int(os.getenv("RATE_LIMIT_GLOBAL_PER_MINUTE", "100"))
RATE_LIMIT_USER_PER_MINUTE = int(os.getenv("RATE_LIMIT_USER_PER_MINUTE", "30"))
RATE_LIMIT_WS_CONNECT_PER_MINUTE = int(os.getenv("RATE_LIMIT_WS_CONNECT_PER_MINUTE", "10"))
RATE_LIMIT_CHAT_PER_MINUTE = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "50"))

LLM_MAX_CONCURRENT_REQUESTS = int(os.getenv("LLM_MAX_CONCURRENT_REQUESTS", "4"))
LLM_MAX_CONCURRENT_PER_USER = int(os.getenv("LLM_MAX_CONCURRENT_PER_USER", "1"))
LLM_QUEUE_TIMEOUT_SECONDS = float(os.getenv("LLM_QUEUE_TIMEOUT_SECONDS", "3"))
LLM_WORKER_COUNT = int(os.getenv("LLM_WORKER_COUNT", "5"))
LLM_QUEUE_STREAM = os.getenv("LLM_QUEUE_STREAM", "llm:chat:stream")
LLM_QUEUE_GROUP = os.getenv("LLM_QUEUE_GROUP", "llm-chat-workers")
LLM_WORKER_BLOCK_MS = int(os.getenv("LLM_WORKER_BLOCK_MS", "5000"))

IMAGE_API_KEY = os.getenv("IMAGE_API_KEY", "")
IMAGE_BASE_URL = os.getenv("IMAGE_BASE_URL", "https://api.openai.com/v1")
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "")

TTS_PROVIDER = os.getenv("TTS_PROVIDER", "openai")
TTS_API_KEY = os.getenv("TTS_API_KEY", "")
TTS_BASE_URL = os.getenv("TTS_BASE_URL", "https://api.openai.com/v1")
TTS_MODEL = os.getenv("TTS_MODEL", "tts-1")
TTS_DEFAULT_VOICE = os.getenv("TTS_DEFAULT_VOICE", "alloy")
TTS_ENABLED = os.getenv("TTS_ENABLED", "false").lower() in {"1", "true", "yes"}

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
REDIS_ALLOW_MEMORY_FALLBACK = os.getenv(
    "REDIS_ALLOW_MEMORY_FALLBACK", "false"
).lower() in {"1", "true", "yes"}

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
LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS = int(os.getenv("LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS", "120"))
LLM_QUEUE_MAX_ATTEMPTS = int(os.getenv("LLM_QUEUE_MAX_ATTEMPTS", "3"))
LLM_QUEUE_DLQ_STREAM = os.getenv("LLM_QUEUE_DLQ_STREAM", "llm:chat:dead-letter")
LLM_QUEUE_RECOVERY_INTERVAL_SECONDS = int(os.getenv("LLM_QUEUE_RECOVERY_INTERVAL_SECONDS", "15"))
LLM_QUEUE_ORPHAN_AGE_SECONDS = int(os.getenv("LLM_QUEUE_ORPHAN_AGE_SECONDS", "30"))
LLM_QUEUE_ORPHAN_BATCH_SIZE = int(os.getenv("LLM_QUEUE_ORPHAN_BATCH_SIZE", "50"))
LLM_QUEUE_DEDUPE_TTL_SECONDS = int(os.getenv("LLM_QUEUE_DEDUPE_TTL_SECONDS", "86400"))
ALLOW_INSECURE_CUSTOM_API_ENDPOINTS = os.getenv(
    "ALLOW_INSECURE_CUSTOM_API_ENDPOINTS", "false"
).lower() in {"1", "true", "yes"}
ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS = os.getenv(
    "ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS", "false"
).lower() in {"1", "true", "yes"}

MEDIA_UPLOAD_CHUNK_SIZE = int(os.getenv("MEDIA_UPLOAD_CHUNK_SIZE", str(1024 * 1024)))
MEDIA_MAX_IMAGE_BYTES = int(os.getenv("MEDIA_MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))
MEDIA_MAX_IMAGE_PIXELS = int(os.getenv("MEDIA_MAX_IMAGE_PIXELS", "25000000"))
MEDIA_MAX_AUDIO_BYTES = int(os.getenv("MEDIA_MAX_AUDIO_BYTES", str(16 * 1024 * 1024)))
MEDIA_MAX_AUDIO_DURATION_SECONDS = float(os.getenv("MEDIA_MAX_AUDIO_DURATION_SECONDS", "300"))
MEDIA_MAX_VIDEO_BYTES = int(os.getenv("MEDIA_MAX_VIDEO_BYTES", str(64 * 1024 * 1024)))
MEDIA_MAX_VIDEO_DURATION_SECONDS = float(os.getenv("MEDIA_MAX_VIDEO_DURATION_SECONDS", "300"))
MEDIA_FFPROBE_BINARY = os.getenv("MEDIA_FFPROBE_BINARY", "ffprobe")
MEDIA_FFPROBE_TIMEOUT_SECONDS = float(os.getenv("MEDIA_FFPROBE_TIMEOUT_SECONDS", "10"))

ASR_PROVIDER = os.getenv("ASR_PROVIDER", "qwen")
ASR_API_KEY = os.getenv("ASR_API_KEY") or os.getenv("QWEN_API_KEY") or os.getenv("LLM_MULTIMODAL_API_KEY", "")
ASR_BASE_URL = os.getenv("ASR_BASE_URL") or os.getenv("QWEN_BASE_URL") or os.getenv("LLM_MULTIMODAL_BASE_URL", "")
ASR_MODEL = os.getenv("ASR_MODEL") or os.getenv("LLM_MULTIMODAL_AUDIO_MODEL", "qwen-omni-turbo")
ASR_PUBLIC_BASE_URL = os.getenv("ASR_PUBLIC_BASE_URL", "").rstrip("/")
ASR_TIMEOUT_SECONDS = float(os.getenv("ASR_TIMEOUT_SECONDS", "120"))

IMAGE_API_KEY = os.getenv("IMAGE_API_KEY", "")
IMAGE_BASE_URL = os.getenv("IMAGE_BASE_URL", "https://api.openai.com/v1")
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "")
IMAGE_TIMEOUT_SECONDS = float(os.getenv("IMAGE_TIMEOUT_SECONDS", "90"))
IMAGE_MAX_PROMPT_CHARS = int(os.getenv("IMAGE_MAX_PROMPT_CHARS", "1000"))
IMAGE_MAX_OUTPUT_BYTES = int(os.getenv("IMAGE_MAX_OUTPUT_BYTES", str(20 * 1024 * 1024)))
IMAGE_MAX_OUTPUT_PIXELS = int(os.getenv("IMAGE_MAX_OUTPUT_PIXELS", "40000000"))
IMAGE_RATE_LIMIT_PER_MINUTE = int(os.getenv("IMAGE_RATE_LIMIT_PER_MINUTE", "3"))

TTS_PROVIDER = os.getenv("TTS_PROVIDER", "qwen")
TTS_API_KEY = os.getenv("TTS_API_KEY") or os.getenv("QWEN_API_KEY") or os.getenv("LLM_MULTIMODAL_API_KEY", "")
TTS_BASE_URL = os.getenv("TTS_BASE_URL", "")
TTS_MODEL = os.getenv("TTS_MODEL") or os.getenv("LLM_MULTIMODAL_AUDIO_MODEL", "qwen-omni-turbo")
TTS_DEFAULT_VOICE = os.getenv("TTS_DEFAULT_VOICE", "Cherry")
TTS_ENABLED = os.getenv("TTS_ENABLED", "false").lower() in {"1", "true", "yes"}
TTS_TIMEOUT_SECONDS = float(os.getenv("TTS_TIMEOUT_SECONDS", "60"))
TTS_MAX_TEXT_CHARS = int(os.getenv("TTS_MAX_TEXT_CHARS", "240"))

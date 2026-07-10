# LLM 服务 — 多模型提供商支持
#
# 智谱AI (GLM) 为主，DeepSeek 为备选，可随时扩展。
# 所有提供商均使用 OpenAI 兼容 API，通过 openai SDK 统一调用。

import os
from openai import OpenAI

from app.managers.api_pool_manager import api_pool_manager

# ===== 模型提供商注册表 =====
PROVIDERS = {
    "zhipu": {
        "api_key": os.getenv("ZHIPU_API_KEY", ""),
        "base_url": os.getenv("ZHIPU_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"),
        "model": os.getenv("ZHIPU_MODEL", "glm-4-flash"),
    },
    "zhipu_multimodal": {
        "api_key": os.getenv("ZHIPU_MULTIMODAL_API_KEY") or os.getenv("ZHIPU_API_KEY", ""),
        "base_url": os.getenv("ZHIPU_MULTIMODAL_BASE_URL") or os.getenv("ZHIPU_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"),
        "model": os.getenv("ZHIPU_MULTIMODAL_MODEL", "glm-4.6v"),
    },
    "deepseek": {
        "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
        "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    },
    "qwen": {
        "api_key": os.getenv("QWEN_API_KEY", ""),
        "base_url": os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        "model": os.getenv("QWEN_MODEL", "qwen-plus"),
    },
    "openai": {
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "base_url": os.getenv("OPENAI_BASE_URL", "https://api.example-relay.com"),
        "model": os.getenv("OPENAI_MODEL", "gpt-5.5"),
    },
}

DEFAULT_PROVIDER = os.getenv("DEFAULT_LLM_PROVIDER", "zhipu")

def _get_client(provider: str) -> OpenAI:
    """获取或创建 OpenAI 客户端（带缓存）"""
    return api_pool_manager.client_for(provider, PROVIDERS[provider])


def chat(
    messages: list[dict],
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    stream: bool = False,
    client: OpenAI | None = None,
) -> str:
    """
    调用 LLM 聊天接口。

    参数:
        messages: 消息列表 [{"role": "user", "content": "..."}, ...]
        provider: 模型提供商 (zhipu / deepseek)，默认使用 DEFAULT_LLM_PROVIDER
        model: 模型名，不传则用该 provider 的默认模型
        temperature: 温度 0-1
        max_tokens: 最大输出 token
        stream: 是否流式

    返回:
        LLM 回复文本
    """
    if client is not None:
        # 使用外部传入的预解析客户端（自定义 provider）
        pass
    else:
        provider = provider or DEFAULT_PROVIDER
        if provider not in PROVIDERS:
            raise ValueError(f"不支持的提供商: {provider}，可用: {list(PROVIDERS.keys())}")
        cfg = PROVIDERS[provider]
        model = model or cfg["model"]
        client = _get_client(provider)

    if stream:
        # 流式返回生成器
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        return _stream_response(response)
    else:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content or ""


def _stream_response(stream):
    """流式响应生成器 — 正确处理所有 delta 类型，避免丢字"""
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        # 内容增量（正常文字输出）
        if delta.content:
            yield delta.content
        # finish_reason 非 None 表示当前 segment 结束，但流仍可能继续
        # 不在此处中断，让上游自然结束


def _get_client_for_custom(endpoint: str, api_key: str) -> OpenAI:
    """为自定义提供商创建临时客户端（不缓存）"""
    return OpenAI(api_key=api_key, base_url=endpoint)


def resolve_chat_params(req_provider: str | None, req_api_key: str | None,
                         req_endpoint: str | None, req_model: str | None):
    """
    解析聊天请求中的提供商参数。
    返回 (provider, client, model) 三元组。
    """
    if req_provider == "custom" and req_endpoint and req_api_key:
        client = _get_client_for_custom(req_endpoint, req_api_key)
        return ("custom", client, req_model or "custom-model")
    elif req_provider and req_provider in PROVIDERS and PROVIDERS[req_provider].get("api_key"):
        provider = req_provider
        cfg = PROVIDERS[provider]
        return (provider, _get_client(provider), req_model or cfg["model"])
    else:
        provider = DEFAULT_PROVIDER
        cfg = PROVIDERS[provider]
        return (provider, _get_client(provider), req_model or cfg["model"])


def list_providers() -> dict:
    """列出所有已配置的提供商及其状态"""
    result = {}
    for name, cfg in PROVIDERS.items():
        result[name] = {
            "model": cfg["model"],
            "base_url": cfg["base_url"],
            "api_key_configured": bool(cfg["api_key"]),
            "is_default": name == DEFAULT_PROVIDER,
        }
    return result

import time
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.config import ALLOW_INSECURE_CUSTOM_API_ENDPOINTS, ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS
from app.llm.gateway import LLMGateway, LLMGatewayError
from app.schemas import ApiConfigRequest, ApiStatusResponse, PingRequest, ProviderStatus
from app.llm.providers import DEFAULT_PROVIDER, PROVIDERS
from app.utils.auth import get_current_user
from app.utils.network_security import UnsafeEndpointError, validate_outbound_base_url

router = APIRouter(prefix="/system", tags=["系统"])


@router.get("/api-status", response_model=ApiStatusResponse)
def api_status(_user_id: int = Depends(get_current_user)):
    providers = []
    current = PROVIDERS.get(DEFAULT_PROVIDER, {})
    for name, cfg in PROVIDERS.items():
        providers.append(
            ProviderStatus(
                name=name,
                model=cfg.get("model"),
                latency_ms=None,
                status="ok" if cfg.get("api_key") else "not_configured",
            )
        )
    providers.append(ProviderStatus(name="custom", status="not_configured"))
    return ApiStatusResponse(
        current_provider=DEFAULT_PROVIDER,
        model=current.get("model", ""),
        providers=providers,
    )


@router.post("/ping")
def ping_provider(data: PingRequest, _user_id: int = Depends(get_current_user)):
    started = time.perf_counter()
    provider = data.provider or "custom"
    status = "ok"
    message = "连接可用"
    gateway = LLMGateway(timeout_seconds=8)
    try:
        endpoint = data.endpoint
        if provider == "custom":
            if not data.api_key or not endpoint or not data.model:
                raise LLMGatewayError("LLM_AUTH_FAILED", "自定义模型配置不完整", "custom")
            endpoint = validate_outbound_base_url(
                endpoint,
                allow_insecure=ALLOW_INSECURE_CUSTOM_API_ENDPOINTS,
                allow_private=ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS,
            )
        resolved_provider, client, model = gateway.resolve_provider(
            provider,
            data.api_key,
            endpoint,
            data.model,
        )
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "只回复 OK"}],
            temperature=0,
            max_tokens=2,
            timeout=8,
        )
        if not response.choices:
            raise LLMGatewayError("LLM_EMPTY_RESPONSE", "模型未返回有效结果", resolved_provider)
    except UnsafeEndpointError as exc:
        status = "unsafe_endpoint"
        message = str(exc)
    except LLMGatewayError as exc:
        status = exc.code
        message = exc.message
    except Exception as exc:
        error = gateway._normalize_error(exc, provider)
        status = error.code
        message = error.message
    latency_ms = int((time.perf_counter() - started) * 1000)
    return {
        "provider": provider,
        "latency_ms": latency_ms,
        "status": status,
        "message": message,
    }


@router.post("/api-config")
def save_api_config(data: ApiConfigRequest, _user_id: int = Depends(get_current_user)):
    if data.provider == "custom":
        if not data.endpoint or not data.api_key or not data.model:
            raise HTTPException(status_code=400, detail="自定义模型配置不完整")
        try:
            validate_outbound_base_url(
                data.endpoint,
                allow_insecure=ALLOW_INSECURE_CUSTOM_API_ENDPOINTS,
                allow_private=ALLOW_PRIVATE_CUSTOM_API_ENDPOINTS,
            )
        except UnsafeEndpointError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif data.provider not in PROVIDERS:
        raise HTTPException(status_code=400, detail="未知模型供应商")
    return {
        "message": "配置由客户端安全存储，并从下一条新消息开始生效。",
        "provider": data.provider,
        "model": data.model,
        "persisted": False,
        "effective_from": "next_request",
    }


@router.get("/error-log/{request_id}")
def get_error_log(request_id: str, user_id: int = Depends(get_current_user)):
    """Query sanitized server error log blocks by request_id."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", request_id):
        raise HTTPException(status_code=400, detail="无效的错误ID")

    log_path = Path(__file__).resolve().parents[2] / "logs" / "error.log"
    if not log_path.exists():
        return {"request_id": request_id, "found": False, "entries": []}

    text = log_path.read_text(encoding="utf-8", errors="replace")
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", line):
            if current:
                block = "\n".join(current)
                if f"request_id={request_id}" in block and _belongs_to_user(block, user_id):
                    blocks.append(_redact_log_block(block))
            current = [line]
        else:
            current.append(line)
    if current:
        block = "\n".join(current)
        if f"request_id={request_id}" in block and _belongs_to_user(block, user_id):
            blocks.append(_redact_log_block(block))

    return {
        "request_id": request_id,
        "found": bool(blocks),
        "entries": blocks[-5:],
    }


def _belongs_to_user(block: str, user_id: int) -> bool:
    return bool(re.search(rf"\buser_id={user_id}\b", block))


def _redact_log_block(block: str) -> str:
    patterns = [
        (r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer ***"),
        (r"token=([A-Za-z0-9._~+/=-]+)", "token=***"),
        (r"(api[_-]?key['\"]?\s*[:=]\s*['\"]?)[^'\"\s,)}]+", r"\1***"),
        (r"(Authorization['\"]?\s*[:=]\s*['\"]?)[^'\"\n]+", r"\1***"),
    ]
    redacted = block
    for pattern, repl in patterns:
        redacted = re.sub(pattern, repl, redacted, flags=re.IGNORECASE)
    return redacted

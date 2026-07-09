import time
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
import httpx

from app.schemas import ApiConfigRequest, ApiStatusResponse, PingRequest, ProviderStatus
from app.llm.providers import DEFAULT_PROVIDER, PROVIDERS

router = APIRouter(prefix="/system", tags=["系统"])


@router.get("/api-status", response_model=ApiStatusResponse)
def api_status():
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
def ping_provider(data: PingRequest):
    started = time.perf_counter()
    provider = data.provider or "custom"
    status = "ok"
    base_url = data.endpoint
    api_key = data.api_key
    if provider != "custom" and provider not in PROVIDERS:
        status = "unknown_provider"
    elif provider != "custom" and not PROVIDERS[provider].get("api_key"):
        status = "not_configured"
    elif provider != "custom":
        cfg = PROVIDERS[provider]
        base_url = cfg.get("base_url")
        api_key = cfg.get("api_key")
    elif not base_url or not api_key:
        status = "not_configured"

    if status == "ok":
        try:
            url = (base_url or "").rstrip("/") + "/models"
            with httpx.Client(timeout=8) as client:
                response = client.get(url, headers={"Authorization": f"Bearer {api_key}"})
            if response.status_code >= 400:
                status = "request_failed"
        except Exception:
            status = "request_failed"
    latency_ms = int((time.perf_counter() - started) * 1000)
    return {"provider": provider, "latency_ms": latency_ms, "status": status}


@router.post("/api-config")
def save_api_config(data: ApiConfigRequest):
    return {
        "message": "API 配置已接收。当前后端配置仍以环境变量为准，客户端自定义配置将由前端本地保存。",
        "provider": data.provider,
        "model": data.model,
    }


@router.get("/error-log/{request_id}")
def get_error_log(request_id: str):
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
                if f"request_id={request_id}" in block:
                    blocks.append(_redact_log_block(block))
            current = [line]
        else:
            current.append(line)
    if current:
        block = "\n".join(current)
        if f"request_id={request_id}" in block:
            blocks.append(_redact_log_block(block))

    return {
        "request_id": request_id,
        "found": bool(blocks),
        "entries": blocks[-5:],
    }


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

"""Validation helpers for user-controlled outbound endpoints."""

from __future__ import annotations

import ipaddress
import socket
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit


class UnsafeEndpointError(ValueError):
    """Raised when an outbound endpoint could reach an unsafe network target."""


def validate_outbound_base_url(
    value: str,
    *,
    allow_insecure: bool = False,
    allow_private: bool = False,
) -> str:
    """Return a normalized API base URL after scheme and DNS/IP validation."""
    raw = (value or "").strip()
    if not raw:
        raise UnsafeEndpointError("API 端点不能为空")

    parsed = urlsplit(raw)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeEndpointError("API 端点仅支持 http 或 https")
    if parsed.scheme == "http" and not allow_insecure:
        raise UnsafeEndpointError("生产环境的自定义 API 必须使用 HTTPS")
    if parsed.username or parsed.password:
        raise UnsafeEndpointError("API 端点不能在 URL 中包含账号或密码")
    if parsed.query or parsed.fragment:
        raise UnsafeEndpointError("API 端点不能包含查询参数或片段")

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeEndpointError("API 端点缺少主机名")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise UnsafeEndpointError("API 端点端口无效") from exc

    try:
        addresses = {
            item[4][0]
            for item in socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        }
    except socket.gaierror as exc:
        raise UnsafeEndpointError("API 端点域名无法解析") from exc
    if not addresses:
        raise UnsafeEndpointError("API 端点域名无法解析")

    if not allow_private:
        for address in addresses:
            try:
                ip = ipaddress.ip_address(address)
            except ValueError as exc:
                raise UnsafeEndpointError("API 端点解析结果无效") from exc
            if not ip.is_global:
                raise UnsafeEndpointError("API 端点不能指向本机、私网或保留地址")

    normalized_path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), parsed.netloc, normalized_path, "", ""))


def build_outbound_request_guard(
    *,
    allow_insecure: bool = False,
    allow_private: bool = False,
) -> Callable[[Any], None]:
    """Revalidate DNS immediately before every custom-provider request."""

    def guard(request: Any) -> None:
        parsed = urlsplit(str(request.url))
        origin = urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        validate_outbound_base_url(
            origin,
            allow_insecure=allow_insecure,
            allow_private=allow_private,
        )

    return guard

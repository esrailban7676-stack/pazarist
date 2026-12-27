"""İstemci IP adresi: hız sınırı ve işlem kaydı aynı adresi kullanır."""

from __future__ import annotations

from starlette.requests import Request

from app.core.config import get_settings


def client_ip(request: Request) -> str:
    """X-Forwarded-For başlığını isteyen herkes yazabilir; yalnızca güvenilen vekil arkasında okunur."""
    if get_settings().trust_proxy_headers:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Vekilin eklediği son adres güvenilirdir; öncekileri istemci uydurabilir
            return forwarded_for.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"

"""Cloudflare Access guard.

When the app is published behind Cloudflare Access, every request that passed the Access login
carries a signed JWT (header ``Cf-Access-Jwt-Assertion``, cookie ``CF_Authorization``). Verifying it
here means a request that reaches the origin directly (bypassing Cloudflare) is rejected too.

Enabled only when ``team_domain`` is set, so local development keeps working without Access.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import jwt
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

EXEMPT_PATHS = ("/health",)
HEADER = "cf-access-jwt-assertion"
COOKIE = "CF_Authorization"

SigningKeyResolver = Callable[[str], Any]


def _jwks_resolver(team_domain: str) -> SigningKeyResolver:
    client = jwt.PyJWKClient(f"https://{team_domain}/cdn-cgi/access/certs", cache_keys=True)
    return lambda token: client.get_signing_key_from_jwt(token).key


class CloudflareAccessMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        *,
        team_domain: str,
        audience: str,
        signing_key_resolver: SigningKeyResolver | None = None,
    ) -> None:
        super().__init__(app)
        self.team_domain = (team_domain or "").strip()
        self.audience = (audience or "").strip()
        self.enabled = bool(self.team_domain)
        if self.enabled and not self.audience:
            # Half-configured must not silently fall open.
            raise ValueError("CF_ACCESS_AUD is required when CF_ACCESS_TEAM_DOMAIN is set")
        self.issuer = f"https://{self.team_domain}"
        self._resolve_key = signing_key_resolver or (_jwks_resolver(self.team_domain) if self.enabled else None)

    def _verify(self, token: str) -> dict[str, Any]:
        key = self._resolve_key(token)
        return jwt.decode(token, key, algorithms=["RS256"], audience=self.audience, issuer=self.issuer)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self.enabled or request.url.path in EXEMPT_PATHS:
            return await call_next(request)
        token = request.headers.get(HEADER) or request.cookies.get(COOKIE)
        if not token:
            return JSONResponse({"detail": "Cloudflare Access token missing"}, status_code=403)
        try:
            claims = await run_in_threadpool(self._verify, token)
        except Exception:  # invalid signature, audience, issuer, expiry, malformed token, JWKS fetch failure
            return JSONResponse({"detail": "Cloudflare Access token invalid"}, status_code=403)
        request.state.access_email = claims.get("email")
        return await call_next(request)

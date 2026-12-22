"""Cloudflare Access JWT guard: every route except /health requires a valid Access token when enabled."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.security.cf_access import CloudflareAccessMiddleware

TEAM = "noxalpha.cloudflareaccess.com"
AUD = "aud-tag-123"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(*, aud=AUD, iss=f"https://{TEAM}", exp_in=300, key=KEY, email="me@example.com"):
    now = int(time.time())
    return jwt.encode(
        {"aud": [aud], "iss": iss, "iat": now, "exp": now + exp_in, "email": email},
        key,
        algorithm="RS256",
        headers={"kid": "k1"},
    )


def make_app(team=TEAM, aud=AUD):
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ui")
    def ui():
        return {"page": "dashboard"}

    app.add_middleware(
        CloudflareAccessMiddleware,
        team_domain=team,
        audience=aud,
        signing_key_resolver=lambda _token: KEY.public_key(),
    )
    return TestClient(app)


def test_health_is_exempt():
    assert make_app().get("/health").status_code == 200


def test_missing_token_is_forbidden():
    r = make_app().get("/ui")
    assert r.status_code == 403
    assert "Cloudflare Access" in r.json()["detail"]


def test_valid_header_token_passes():
    r = make_app().get("/ui", headers={"Cf-Access-Jwt-Assertion": token()})
    assert r.status_code == 200


def test_valid_cookie_token_passes():
    c = make_app()
    c.cookies.set("CF_Authorization", token())
    assert c.get("/ui").status_code == 200


@pytest.mark.parametrize(
    "bad",
    [
        {"aud": "someone-else"},
        {"iss": "https://evil.cloudflareaccess.com"},
        {"exp_in": -60},
        {"key": OTHER_KEY},
    ],
    ids=["wrong-audience", "wrong-issuer", "expired", "wrong-signature"],
)
def test_invalid_tokens_are_forbidden(bad):
    r = make_app().get("/ui", headers={"Cf-Access-Jwt-Assertion": token(**bad)})
    assert r.status_code == 403


def test_garbage_token_is_forbidden():
    assert make_app().get("/ui", headers={"Cf-Access-Jwt-Assertion": "not-a-jwt"}).status_code == 403


def test_disabled_when_team_domain_unset():
    assert make_app(team="", aud="").get("/ui").status_code == 200


def test_half_configured_fails_closed():
    with pytest.raises(ValueError):
        make_app(team=TEAM, aud="").get("/ui")


def test_main_app_is_guarded_when_access_env_is_set(monkeypatch):
    import importlib

    import app.config.settings as settings_mod
    import app.main as main_mod

    monkeypatch.setenv("CF_ACCESS_TEAM_DOMAIN", TEAM)
    monkeypatch.setenv("CF_ACCESS_AUD", AUD)
    settings_mod.get_settings.cache_clear()
    try:
        guarded = importlib.reload(main_mod)
        client = TestClient(guarded.app)
        assert client.get("/health").status_code == 200
        assert client.get("/ui").status_code == 403
        assert client.get("/api/watches").status_code == 403
    finally:
        monkeypatch.delenv("CF_ACCESS_TEAM_DOMAIN")
        monkeypatch.delenv("CF_ACCESS_AUD")
        settings_mod.get_settings.cache_clear()
        importlib.reload(main_mod)

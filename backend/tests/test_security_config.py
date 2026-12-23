import secrets

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app

BASE = {"database_url": "postgresql+psycopg://user:pw@db.example.com/careerlens"}


def make(**overrides: object) -> Settings:
    values = {**BASE, "secret_key": secrets.token_urlsafe(48), "environment": "production",
              "cors_origins": ["https://app.example.com"], **overrides}
    return Settings(_env_file=None, **values)


def test_a_strong_production_configuration_is_accepted() -> None:
    settings = make()
    assert settings.is_production and settings.docs_enabled is False


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"secret_key": "short"}, "at least 32 characters"),
        ({"secret_key": "a" * 40}, "low-entropy"),
        ({"secret_key": "change-me-to-a-random-secret-" + secrets.token_urlsafe(24)}, "placeholder"),
        ({"secret_key": "Your-Secret-" + secrets.token_urlsafe(30)}, "placeholder"),
        ({"cors_origins": ["*"]}, "not '\\*'"),
        ({"cors_origins": ["https://app.example.com", "*"]}, "not '\\*'"),
        ({"cors_origins": ["http://app.example.com"]}, "must use https"),
        ({"cors_origins": ["http://localhost:5173"]}, "must use https"),
    ],
)
def test_unsafe_production_settings_stop_the_app_from_starting(overrides: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        make(**overrides)


def test_all_problems_are_reported_together() -> None:
    with pytest.raises(ValidationError) as caught:
        make(secret_key="short", cors_origins=["*"])
    text = str(caught.value)
    assert "at least 32 characters" in text and "not '*'" in text


def test_development_keeps_the_convenient_defaults() -> None:
    settings = make(environment="development", secret_key="dev-secret", cors_origins=["http://localhost:5173"])
    assert settings.docs_enabled is True and settings.is_production is False


@pytest.mark.parametrize("environment", ["development", "production"])
def test_an_empty_secret_is_never_accepted(environment: str) -> None:
    with pytest.raises(ValidationError, match="must not be empty"):
        make(environment=environment, secret_key="   ")


def test_the_production_check_ignores_the_case_of_the_environment_name() -> None:
    with pytest.raises(ValidationError):
        make(environment="PRODUCTION", secret_key="short")


def test_docs_can_be_forced_on_or_off() -> None:
    assert make(enable_docs=True).docs_enabled is True
    assert make(environment="development", secret_key="dev", cors_origins=["http://x"], enable_docs=False).docs_enabled is False


def client_for(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_docs_and_the_openapi_schema_are_not_served_in_production() -> None:
    client = client_for(make())
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404, path
    assert client.get("/").json()["docs"] is None


def test_docs_are_served_in_development() -> None:
    client = client_for(make(environment="development", secret_key="dev", cors_origins=["http://localhost:5173"]))
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_hardening_headers_are_on_every_api_response() -> None:
    response = client_for(make()).get("/")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    assert response.headers["cache-control"] == "no-store"
    assert "camera=()" in response.headers["permissions-policy"]


def test_hsts_is_only_sent_in_production() -> None:
    production = client_for(make()).get("/")
    development = client_for(make(environment="development", secret_key="dev", cors_origins=["http://localhost:5173"])).get("/")

    assert production.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    assert "strict-transport-security" not in development.headers


def test_swagger_keeps_working_because_it_is_exempt_from_the_strict_csp() -> None:
    client = client_for(make(environment="development", secret_key="dev", cors_origins=["http://localhost:5173"]))
    docs = client.get("/docs")

    assert "content-security-policy" not in docs.headers
    assert docs.headers["x-content-type-options"] == "nosniff"


def test_error_responses_carry_the_headers_too() -> None:
    response = client_for(make()).get("/does-not-exist")
    assert response.status_code == 404
    assert response.headers["x-content-type-options"] == "nosniff"


def test_only_listed_origins_get_cors_headers() -> None:
    client = client_for(make())
    allowed = client.get("/", headers={"Origin": "https://app.example.com"})
    other = client.get("/", headers={"Origin": "https://evil.example.net"})

    assert allowed.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "access-control-allow-origin" not in other.headers


def preflight(client: TestClient, method: str, headers: str):
    return client.options("/auth/login", headers={
        "Origin": "https://app.example.com",
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": headers,
    })


def test_preflight_allows_the_methods_and_headers_the_app_uses() -> None:
    response = preflight(client_for(make()), "DELETE", "authorization, content-type")
    assert response.status_code == 200
    assert "DELETE" in response.headers["access-control-allow-methods"]


@pytest.mark.parametrize(("method", "headers"), [("TRACE", "content-type"), ("POST", "x-evil-header")])
def test_preflight_rejects_unexpected_methods_and_headers(method: str, headers: str) -> None:
    assert preflight(client_for(make()), method, headers).status_code == 400


def test_oversized_bodies_are_rejected_before_they_are_read() -> None:
    client = client_for(make(max_request_bytes=1000))
    response = client.post("/auth/login", content=b"x" * 2000,
                           headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://app.example.com"})

    assert response.status_code == 413
    assert response.json() == {"detail": "Request body is too large"}
    assert response.headers["x-content-type-options"] == "nosniff", "headers must be on early rejections"
    assert response.headers["access-control-allow-origin"] == "https://app.example.com", "the browser must be able to read the error"


def test_bodies_within_the_limit_are_not_blocked() -> None:
    client = client_for(make(max_request_bytes=1000))
    response = client.post("/auth/login", data={"username": "a@b.co", "password": "x"})
    assert response.status_code != 413

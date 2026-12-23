from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from starlette.requests import Request

from app.core import rate_limit, security
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter, client_ip
from app.services import user_service
from app.services.pdf_parser import PdfExtractionError, extract_text_from_pdf
from tests.test_analyses_api import BACKEND_JD, analyze, register_and_login, upload_resume
from tests.test_resume_parser import SAMPLE_RESUME_TEXT, build_pdf

PASSWORD = "supersecret123"


def register(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client: TestClient, email: str, password: str = PASSWORD, headers: dict | None = None):
    return client.post("/auth/login", data={"username": email, "password": password}, headers=headers or {})


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def user_id_of(client: TestClient, headers: dict) -> str:
    return client.get("/auth/me", headers=headers).json()["id"]


# ---- tokens ------------------------------------------------------------------------------


def test_tokens_carry_issue_and_expiry_times() -> None:
    claims = jwt.decode(security.create_access_token("abc"), settings.secret_key, algorithms=["HS256"])
    assert claims["sub"] == "abc"
    assert claims["exp"] - claims["iat"] == security.ACCESS_TOKEN_EXPIRE_MINUTES * 60


@pytest.fixture
def valid_id(client: TestClient) -> str:
    headers = register_and_login(client, "tok@example.com")
    return user_id_of(client, headers)


def forge(payload: dict, key: str = "", algorithm: str = "HS256") -> str:
    return jwt.encode(payload, key or settings.secret_key, algorithm=algorithm)


def future(minutes: int = 30) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def test_a_properly_signed_token_is_accepted(client: TestClient, valid_id: str) -> None:
    token = forge({"sub": valid_id, "exp": future()})
    assert client.get("/auth/me", headers=bearer(token)).status_code == 200


@pytest.mark.parametrize(
    "build",
    [
        pytest.param(lambda uid: forge({"sub": uid}), id="no-exp-claim"),
        pytest.param(lambda uid: forge({"sub": uid, "exp": future(-5)}), id="expired"),
        pytest.param(lambda uid: forge({"exp": future()}), id="no-sub-claim"),
        pytest.param(lambda uid: forge({"sub": 12345, "exp": future()}), id="numeric-sub"),
        pytest.param(lambda uid: forge({"sub": "not-a-uuid", "exp": future()}), id="sub-not-a-uuid"),
        pytest.param(lambda uid: forge({"sub": uid, "exp": future()}, key="x" * 40), id="wrong-signing-key"),
        pytest.param(lambda uid: forge({"sub": uid, "exp": future()}, key="x" * 80, algorithm="HS512"), id="other-algorithm"),
        pytest.param(lambda uid: jwt.encode({"sub": uid, "exp": future()}, "", algorithm="none"), id="alg-none"),
        pytest.param(lambda uid: "not.a.token", id="garbage"),
        pytest.param(lambda uid: forge({"sub": uid, "exp": future()}) + "tampered", id="tampered-signature"),
    ],
)
def test_forged_malformed_and_expired_tokens_are_rejected(client: TestClient, valid_id: str, build) -> None:
    response = client.get("/auth/me", headers=bearer(build(valid_id)))
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_a_token_for_a_deleted_user_stops_working(client: TestClient) -> None:
    headers = register_and_login(client, "gone@example.com")
    response = client.request("DELETE", "/auth/me", headers=headers, json={"password": PASSWORD})
    assert response.status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


# ---- passwords ---------------------------------------------------------------------------


def test_hashing_refuses_input_bcrypt_would_silently_truncate() -> None:
    with pytest.raises(ValueError):
        security.hash_password("a" * 73)


def test_verifying_never_truncates_a_longer_guess() -> None:
    stored = security.hash_password("a" * 72)
    assert security.verify_password("a" * 72, stored) is True
    assert security.verify_password("a" * 72 + "extra", stored) is False


@pytest.mark.parametrize(
    ("password", "accepted"),
    [("a" * 72, True), ("a" * 73, False), ("\U0001f512" * 18, True), ("\U0001f512" * 19, False), ("\u00e9" * 36, True), ("\u00e9" * 37, False)],
)
def test_the_72_limit_counts_bytes_not_characters(client: TestClient, password: str, accepted: bool) -> None:
    response = register(client, f"len{len(password)}{ord(password[0])}@example.com", password)
    assert (response.status_code == 201) is accepted
    if accepted:
        assert login(client, f"len{len(password)}{ord(password[0])}@example.com", password).status_code == 200
    else:
        assert response.status_code == 422 and "72" in response.text


def test_a_longer_password_cannot_log_in_by_sharing_the_first_72_bytes(client: TestClient) -> None:
    register(client, "prefix@example.com", "a" * 72)
    assert login(client, "prefix@example.com", "a" * 72 + "zzz").status_code == 401


# ---- accounts ----------------------------------------------------------------------------


def test_email_addresses_are_case_insensitive(client: TestClient) -> None:
    created = register(client, "Mixed.Case@Example.COM")
    assert created.status_code == 201 and created.json()["email"] == "mixed.case@example.com"

    assert register(client, "mixed.case@example.com").status_code == 409
    assert register(client, "MIXED.CASE@EXAMPLE.COM").status_code == 409
    assert login(client, "MIXED.case@example.com").status_code == 200


def test_unknown_accounts_and_wrong_passwords_look_identical(client: TestClient) -> None:
    register(client, "real@example.com")
    unknown = login(client, "nobody@example.com")
    wrong = login(client, "real@example.com", "not-the-password")

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() == {"detail": "Incorrect email or password"}


def test_unknown_accounts_still_cost_a_password_check(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    real_verify = user_service.verify_password
    seen: list[str] = []

    def spy(plain: str, hashed: str) -> bool:
        seen.append(hashed)
        return real_verify(plain, hashed)

    monkeypatch.setattr(user_service, "verify_password", spy)
    login(client, "nobody@example.com")

    assert seen == [security.dummy_hash()], "no hash check means a timing difference reveals which emails exist"


def test_deleting_an_account_removes_everything_it_owns(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.models.analysis import Analysis
    from app.models.resume import Resume
    from tests.conftest import TestingSessionLocal

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    alice, bob = register_and_login(client, "alice-del@example.com"), register_and_login(client, "bob-del@example.com")
    alice_id = user_id_of(client, alice)
    for headers in (alice, bob):
        analyze(client, headers, upload_resume(client, headers), BACKEND_JD)
    assert (tmp_path / alice_id).is_dir() and any((tmp_path / alice_id).iterdir())

    assert client.request("DELETE", "/auth/me", headers=alice, json={"password": PASSWORD}).status_code == 204

    assert not (tmp_path / alice_id).exists(), "stored PDFs must be deleted too"
    with TestingSessionLocal() as db:
        assert db.query(Resume).count() == 1 and db.query(Analysis).count() == 1, "only bob's data remains"
    assert login(client, "alice-del@example.com").status_code == 401
    assert client.get("/analyses", headers=bob).status_code == 200 and len(client.get("/analyses", headers=bob).json()) == 1


def test_deleting_needs_the_right_password_and_a_login(client: TestClient) -> None:
    headers = register_and_login(client, "keep@example.com")

    assert client.request("DELETE", "/auth/me", headers=headers, json={"password": "wrong-password"}).status_code == 403
    assert client.request("DELETE", "/auth/me", headers=headers, json={}).status_code == 422
    assert client.request("DELETE", "/auth/me", json={"password": PASSWORD}).status_code == 401
    assert client.get("/auth/me", headers=headers).status_code == 200, "the account must still exist"


def test_wrong_passwords_on_the_delete_endpoint_count_as_failed_logins(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "login_failures_per_email_and_ip", 3)
    headers = register_and_login(client, "guess@example.com")

    for _ in range(3):
        assert client.request("DELETE", "/auth/me", headers=headers, json={"password": "nope-nope"}).status_code == 403
    blocked = client.request("DELETE", "/auth/me", headers=headers, json={"password": PASSWORD})
    assert blocked.status_code == 429, "even the right password is refused once the limit is hit"


# ---- rate limits -------------------------------------------------------------------------


def test_the_limiter_counts_a_sliding_window() -> None:
    now = [1000.0]
    limiter = SlidingWindowLimiter(clock=lambda: now[0])

    assert limiter.retry_after("k", 2, 60) is None
    limiter.record("k", 60)
    now[0] += 10
    limiter.record("k", 60)
    assert limiter.retry_after("k", 2, 60) == 51, "the first hit expires 60s after it happened"

    now[0] += 50.5
    assert limiter.retry_after("k", 2, 60) is None, "the oldest hit has left the window"
    assert limiter.retry_after("other", 2, 60) is None, "keys are independent"
    limiter.record("k", 60)
    limiter.clear("k")
    assert limiter.retry_after("k", 1, 60) is None


def test_a_busy_limiter_forgets_idle_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    limiter = SlidingWindowLimiter(clock=lambda: now[0])
    monkeypatch.setattr(rate_limit, "PRUNE_THRESHOLD", 50)

    for number in range(60):
        limiter.record(f"old-{number}", 60)
    now[0] += 7200
    limiter.record("fresh", 60)
    for number in range(60):
        limiter.record(f"new-{number}", 60)

    assert not any(key.startswith("old-") for key in limiter._events)


def request_with(forwarded: str | None, client_host: str = "9.9.9.9") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (client_host, 1234)})


def test_forwarded_headers_are_ignored_unless_a_proxy_is_trusted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "trust_proxy_headers", False)
    assert client_ip(request_with("1.1.1.1")) == "9.9.9.9"


def test_a_trusted_proxy_uses_the_last_forwarded_address_the_client_cannot_forge(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "trust_proxy_headers", True)
    assert client_ip(request_with("6.6.6.6, 1.1.1.1, 2.2.2.2")) == "2.2.2.2"
    assert client_ip(request_with(None)) == "9.9.9.9"
    assert client_ip(request_with("  ")) == "9.9.9.9"


def test_too_many_login_attempts_from_one_address_are_refused(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "login_attempts_per_ip", 3)
    register(client, "ip@example.com")

    assert [login(client, "ip@example.com").status_code for _ in range(3)] == [200, 200, 200]
    blocked = login(client, "ip@example.com")
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    assert "Too many attempts" in blocked.json()["detail"]


def test_repeated_failures_lock_one_account_from_one_address_only(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "login_failures_per_email_and_ip", 3)
    register(client, "victim@example.com")
    register(client, "bystander@example.com")

    assert [login(client, "victim@example.com", "wrong-pass-1").status_code for _ in range(3)] == [401] * 3
    assert login(client, "victim@example.com").status_code == 429, "even the correct password waits"
    assert login(client, "bystander@example.com").status_code == 200, "other accounts are unaffected"


def test_a_successful_login_clears_the_failure_count(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "login_failures_per_email_and_ip", 3)
    register(client, "typo@example.com")

    for _ in range(2):
        assert login(client, "typo@example.com", "wrong-pass-1").status_code == 401
    assert login(client, "typo@example.com").status_code == 200
    for _ in range(2):
        assert login(client, "typo@example.com", "wrong-pass-1").status_code == 401
    assert login(client, "typo@example.com").status_code == 200


def test_case_changes_do_not_dodge_the_account_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "login_failures_per_email_and_ip", 2)
    register(client, "case@example.com")

    login(client, "case@example.com", "wrong-pass-1")
    login(client, "CASE@example.com", "wrong-pass-1")
    assert login(client, "Case@Example.com").status_code == 429


def test_guessing_from_many_addresses_still_hits_the_per_account_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "trust_proxy_headers", True)
    monkeypatch.setattr(settings, "login_failures_per_email", 3)
    register(client, "spread@example.com")

    for number in range(3):
        assert login(client, "spread@example.com", "wrong-pass-1", {"X-Forwarded-For": f"10.0.0.{number}"}).status_code == 401
    assert login(client, "spread@example.com", PASSWORD, {"X-Forwarded-For": "10.0.0.99"}).status_code == 429


def test_a_forged_forwarded_header_does_not_reset_the_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "trust_proxy_headers", False)
    monkeypatch.setattr(settings, "login_attempts_per_ip", 2)

    statuses = [login(client, "x@example.com", "wrong-pass-1", {"X-Forwarded-For": f"8.8.8.{n}"}).status_code for n in range(4)]
    assert statuses == [401, 401, 429, 429]


def test_registration_is_limited_per_address(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "register_per_ip_per_hour", 2)

    assert register(client, "r1@example.com").status_code == 201
    assert register(client, "r1@example.com").status_code == 409, "a duplicate still uses an attempt"
    assert register(client, "r2@example.com").status_code == 429


def test_uploads_are_limited_per_user_not_per_address(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(settings, "upload_per_user_per_hour", 1)
    heavy, light = register_and_login(client, "heavy@example.com"), register_and_login(client, "light@example.com")

    def upload(headers: dict) -> int:
        return client.post("/resumes/upload", headers=headers,
                           files={"file": ("r.pdf", build_pdf(SAMPLE_RESUME_TEXT), "application/pdf")}).status_code

    assert upload(heavy) == 201
    assert upload(heavy) == 429
    assert upload(light) == 201


def test_analyses_are_limited_per_user(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(settings, "analysis_per_user_per_hour", 2)
    headers = register_and_login(client, "analyst@example.com")
    resume_id = upload_resume(client, headers)

    assert [analyze(client, headers, resume_id, BACKEND_JD).status_code for _ in range(3)] == [201, 201, 429]


# ---- uploads -----------------------------------------------------------------------------


def pdf_with_pages(count: int) -> bytes:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    for number in range(count):
        pdf.add_page()
        pdf.cell(0, 10, f"Page {number} Python developer")
    return bytes(pdf.output())


def test_pdfs_with_too_many_pages_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "max_pdf_pages", 3)
    assert "Page 2" in extract_text_from_pdf(pdf_with_pages(3))
    with pytest.raises(PdfExtractionError, match="4 pages; the limit is 3"):
        extract_text_from_pdf(pdf_with_pages(4))


def test_the_upload_endpoint_reports_the_page_limit(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(settings, "max_pdf_pages", 2)
    headers = register_and_login(client, "pages@example.com")

    response = client.post("/resumes/upload", headers=headers,
                           files={"file": ("long.pdf", pdf_with_pages(5), "application/pdf")})
    assert response.status_code == 422 and "limit is 2" in response.json()["detail"]
    assert not any(tmp_path.rglob("*.pdf")), "a rejected file must not be stored"

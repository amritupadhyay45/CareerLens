from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from tests.test_resume_parser import SAMPLE_RESUME_TEXT, build_pdf


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Jane Doe"},
    )
    response = client.post(
        "/auth/login",
        data={"username": email, "password": "supersecret123"},
    )
    return response.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def upload_sample(client: TestClient, token: str, filename: str = "resume.pdf") -> dict:
    response = client.post(
        "/resumes/upload",
        headers=auth_headers(token),
        files={"file": (filename, build_pdf(SAMPLE_RESUME_TEXT), "application/pdf")},
    )
    return response


def test_upload_resume_returns_parsed_data(client: TestClient) -> None:
    token = register_and_login(client, "uploader@example.com")
    response = upload_sample(client, token)
    assert response.status_code == 201

    body = response.json()
    assert body["original_filename"] == "resume.pdf"
    assert body["file_size_bytes"] > 0
    assert "Python" in body["parsed_data"]["skills"]
    assert body["parsed_data"]["emails"] == ["jane.doe@example.com"]


def test_upload_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/resumes/upload",
        files={"file": ("resume.pdf", build_pdf(SAMPLE_RESUME_TEXT), "application/pdf")},
    )
    assert response.status_code == 401


def test_upload_rejects_non_pdf_content_type(client: TestClient) -> None:
    token = register_and_login(client, "wrongtype@example.com")
    response = client.post(
        "/resumes/upload",
        headers=auth_headers(token),
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert response.status_code == 415


def test_upload_rejects_fake_pdf(client: TestClient) -> None:
    token = register_and_login(client, "fakepdf@example.com")
    response = client.post(
        "/resumes/upload",
        headers=auth_headers(token),
        files={"file": ("resume.pdf", b"not really a pdf", "application/pdf")},
    )
    assert response.status_code == 400


def test_list_resumes_only_returns_own(client: TestClient) -> None:
    alice_token = register_and_login(client, "alice@example.com")
    bob_token = register_and_login(client, "bob@example.com")

    upload_sample(client, alice_token)
    upload_sample(client, bob_token)

    alice_resumes = client.get("/resumes", headers=auth_headers(alice_token)).json()
    assert len(alice_resumes) == 1
    assert alice_resumes[0]["original_filename"] == "resume.pdf"


def test_get_other_users_resume_returns_404(client: TestClient) -> None:
    alice_token = register_and_login(client, "alice2@example.com")
    bob_token = register_and_login(client, "bob2@example.com")

    resume_id = upload_sample(client, alice_token).json()["id"]
    response = client.get(
        f"/resumes/{resume_id}", headers=auth_headers(bob_token)
    )
    assert response.status_code == 404

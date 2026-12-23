from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services import llm_service
from tests.test_analyses_api import BACKEND_JD, analyze, register_and_login, upload_resume


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def good_draft() -> dict:
    return {
        "summary": "Backend engineer who builds microservices with Python and Docker.",
        "skills": ["Python", "FastAPI", "Docker", "Kubernetes"],
        "experience": [
            {
                "title": "Software Engineer",
                "organization": "Acme Corp",
                "dates": "2021 - Present",
                "bullets": [
                    {
                        "text": "Engineered microservices in Python and Docker",
                        "source_quote": "Built microservices with Python and Docker",
                    },
                    {
                        "text": "Led 40 engineers to build microservices",
                        "source_quote": "Built microservices with Python and Docker",
                    },
                ],
            }
        ],
        "projects": [],
        "education": [],
        "certifications": [],
    }


@pytest.fixture
def draft_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    calls: list[dict] = []

    def fake(**kwargs: object) -> dict:
        calls.append(kwargs)
        return {"draft": good_draft(), "model": "fake", "usage": {}}

    monkeypatch.setattr(llm_service, "generate_optimized_draft", fake)
    return calls


def setup(client: TestClient, email: str) -> tuple[dict, str]:
    headers = register_and_login(client, email)
    resume_id = upload_resume(client, headers)
    return headers, analyze(client, headers, resume_id, BACKEND_JD).json()["id"]


def url(analysis_id: str, suffix: str = "") -> str:
    return f"/analyses/{analysis_id}/optimized{suffix}"


def test_nothing_exists_until_it_is_generated(client: TestClient) -> None:
    headers, analysis_id = setup(client, "o1@example.com")
    assert client.get(url(analysis_id), headers=headers).status_code == 404


def test_generate_verifies_and_stores_the_draft(client: TestClient, draft_calls: list[dict]) -> None:
    headers, analysis_id = setup(client, "o2@example.com")

    response = client.post(url(analysis_id), headers=headers)
    assert response.status_code == 200
    body = response.json()

    assert body["template"] == "classic" and body["edited"] is False
    assert body["content"]["header"]["name"] == "Jane Doe"
    assert body["content"]["skills"] == ["Python", "FastAPI", "Docker"]
    bullets = body["content"]["experience"][0]["bullets"]
    assert bullets[0]["status"] == "optimized"
    assert bullets[0]["original"] == "Built microservices with Python and Docker"
    assert bullets[1]["status"] == "kept_original", "the invented '40 engineers' must not survive"
    assert "40" not in bullets[1]["text"]
    assert body["report"]["reverted"] == 1

    assert client.get(url(analysis_id), headers=headers).json()["content"] == body["content"]
    assert "Jane Doe" in draft_calls[0]["resume_text"]
    assert "FastAPI" in draft_calls[0]["job_description"]


def test_edits_are_saved_and_marked_as_edited(client: TestClient, draft_calls: list[dict]) -> None:
    headers, analysis_id = setup(client, "o3@example.com")
    content = client.post(url(analysis_id), headers=headers).json()["content"]
    content["summary"] = "My own summary."

    response = client.put(url(analysis_id), headers=headers, json={"content": content, "template": "modern"})
    assert response.status_code == 200
    saved = client.get(url(analysis_id), headers=headers).json()
    assert (saved["template"], saved["edited"], saved["content"]["summary"]) == (
        "modern", True, "My own summary."
    )

    regenerated = client.post(url(analysis_id), headers=headers).json()
    assert regenerated["edited"] is False
    assert regenerated["content"]["summary"] != "My own summary."


def test_saving_before_generating_is_a_404(client: TestClient) -> None:
    headers, analysis_id = setup(client, "o4@example.com")
    body = {"content": {"header": {}, "summary": "x"}, "template": "classic"}
    assert client.put(url(analysis_id), headers=headers, json=body).status_code == 404


@pytest.mark.parametrize("template", ["classic", "modern", "professional"])
def test_pdf_download_returns_a_pdf_for_unsaved_edits(client: TestClient, template: str) -> None:
    headers, analysis_id = setup(client, f"o5-{template}@example.com")
    content = {"header": {"name": "Draft Person"}, "summary": "Unsaved summary text."}

    response = client.post(url(analysis_id, "/pdf"), headers=headers, json={"content": content, "template": template})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "attachment" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")


def test_pdf_request_validation(client: TestClient) -> None:
    headers, analysis_id = setup(client, "o6@example.com")
    path = url(analysis_id, "/pdf")
    assert client.post(path, headers=headers, json={"content": {}, "template": "fancy"}).status_code == 422
    too_long = {"content": {"summary": "x" * 1001}, "template": "classic"}
    assert client.post(path, headers=headers, json=too_long).status_code == 422
    many = {"content": {"skills": ["a"] * 41}, "template": "classic"}
    assert client.post(path, headers=headers, json=many).status_code == 422


@pytest.mark.parametrize(
    ("error_name", "expected_status"),
    [("LLMNotConfiguredError", 503), ("LLMUnavailableError", 503), ("LLMResponseError", 502)],
)
def test_failures_are_reported_and_nothing_is_saved(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, error_name: str, expected_status: int
) -> None:
    def failing(**_kwargs: object) -> dict:
        raise getattr(llm_service, error_name)("secret provider detail")

    monkeypatch.setattr(llm_service, "generate_optimized_draft", failing)
    headers, analysis_id = setup(client, f"o7-{error_name}@example.com")

    response = client.post(url(analysis_id), headers=headers)
    assert response.status_code == expected_status
    assert "secret provider detail" not in response.text
    assert client.get(url(analysis_id), headers=headers).status_code == 404


def test_generation_is_rate_limited_per_user(
    client: TestClient, draft_calls: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "optimize_max_per_hour", 2)
    headers, analysis_id = setup(client, "o8@example.com")

    assert client.post(url(analysis_id), headers=headers).status_code == 200
    assert client.post(url(analysis_id), headers=headers).status_code == 200
    assert client.post(url(analysis_id), headers=headers).status_code == 429
    assert len(draft_calls) == 2


def test_failed_generations_do_not_use_up_the_allowance(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "optimize_max_per_hour", 1)

    def failing(**_kwargs: object) -> dict:
        raise llm_service.LLMUnavailableError("down")

    monkeypatch.setattr(llm_service, "generate_optimized_draft", failing)
    headers, analysis_id = setup(client, "o9@example.com")
    for _ in range(3):
        assert client.post(url(analysis_id), headers=headers).status_code == 503

    monkeypatch.setattr(
        llm_service, "generate_optimized_draft",
        lambda **_kwargs: {"draft": good_draft(), "model": "fake", "usage": {}},
    )
    assert client.post(url(analysis_id), headers=headers).status_code == 200


def test_other_users_cannot_touch_it(client: TestClient, draft_calls: list[dict]) -> None:
    alice, analysis_id = setup(client, "alice9@example.com")
    bob = register_and_login(client, "bob9@example.com")
    client.post(url(analysis_id), headers=alice)
    body = {"content": {"header": {}}, "template": "classic"}

    assert client.get(url(analysis_id), headers=bob).status_code == 404
    assert client.post(url(analysis_id), headers=bob).status_code == 404
    assert client.put(url(analysis_id), headers=bob, json=body).status_code == 404
    assert client.delete(url(analysis_id), headers=bob).status_code == 404
    assert client.post(url(analysis_id, "/pdf"), headers=bob, json=body).status_code == 404
    assert client.get(url(analysis_id)).status_code == 401
    assert len(draft_calls) == 1


def test_delete_and_cascade(client: TestClient, draft_calls: list[dict]) -> None:
    from app.models.optimized_resume import OptimizedResume
    from tests.conftest import TestingSessionLocal

    headers, analysis_id = setup(client, "o10@example.com")
    client.post(url(analysis_id), headers=headers)
    assert client.delete(url(analysis_id), headers=headers).status_code == 204
    assert client.get(url(analysis_id), headers=headers).status_code == 404

    client.post(url(analysis_id), headers=headers)
    client.delete(f"/analyses/{analysis_id}", headers=headers)
    with TestingSessionLocal() as db:
        assert db.query(OptimizedResume).count() == 0

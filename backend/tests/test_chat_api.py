from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services import llm_service
from tests.test_analyses_api import BACKEND_JD, analyze, register_and_login, upload_resume


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    recorded: list[dict] = []

    def fake_reply(**kwargs: object) -> dict:
        recorded.append(kwargs)
        return {"reply": f"Answer {len(recorded)}", "model": "fake", "usage": {}}

    monkeypatch.setattr(llm_service, "generate_chat_reply", fake_reply)
    return recorded


def setup_analysis(client: TestClient, email: str) -> tuple[dict, str]:
    headers = register_and_login(client, email)
    resume_id = upload_resume(client, headers)
    return headers, analyze(client, headers, resume_id, BACKEND_JD).json()["id"]


def send(client: TestClient, headers: dict, analysis_id: str, message: str):
    return client.post(f"/analyses/{analysis_id}/chat", headers=headers, json={"message": message})


def test_message_is_answered_and_saved_in_order(client: TestClient, calls: list[dict]) -> None:
    headers, analysis_id = setup_analysis(client, "c1@example.com")

    response = send(client, headers, analysis_id, "What should I learn first?")
    assert response.status_code == 200
    assert [m["role"] for m in response.json()["messages"]] == ["user", "assistant"]

    thread = client.get(f"/analyses/{analysis_id}/chat", headers=headers).json()["messages"]
    assert [(m["role"], m["content"]) for m in thread] == [
        ("user", "What should I learn first?"),
        ("assistant", "Answer 1"),
    ]


def test_model_receives_context_and_history(client: TestClient, calls: list[dict]) -> None:
    headers, analysis_id = setup_analysis(client, "c2@example.com")
    send(client, headers, analysis_id, "First question")
    send(client, headers, analysis_id, "Second question")

    first, second = calls
    assert first["history"] == []
    assert second["history"] == [
        {"role": "user", "content": "First question"},
        {"role": "assistant", "content": "Answer 1"},
    ]
    assert second["message"] == "Second question"
    assert "Jane Doe" in second["resume_text"]
    assert "FastAPI" in second["job_description"]
    assert "Kubernetes" in second["analysis"]["missing_skills"]


def test_history_is_limited_and_starts_with_a_user_turn(
    client: TestClient, calls: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "chat_history_messages", 5)
    headers, analysis_id = setup_analysis(client, "c3@example.com")
    for number in range(5):
        send(client, headers, analysis_id, f"Question {number}")

    history = calls[-1]["history"]
    assert len(history) <= 5
    assert history[0]["role"] == "user"
    assert history[-1] == {"role": "assistant", "content": "Answer 4"}


@pytest.mark.parametrize(
    ("error_name", "expected_status"),
    [("LLMNotConfiguredError", 503), ("LLMUnavailableError", 503), ("LLMResponseError", 502)],
)
def test_failures_return_clear_errors_and_save_nothing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, error_name: str, expected_status: int
) -> None:
    def failing(**_kwargs: object) -> dict:
        raise getattr(llm_service, error_name)("secret provider detail")

    monkeypatch.setattr(llm_service, "generate_chat_reply", failing)
    headers, analysis_id = setup_analysis(client, f"c4-{error_name}@example.com")

    response = send(client, headers, analysis_id, "Hello there")
    assert response.status_code == expected_status
    assert "secret provider detail" not in response.text
    assert client.get(f"/analyses/{analysis_id}/chat", headers=headers).json()["messages"] == []


def test_rate_limit_returns_429_and_saves_nothing_more(
    client: TestClient, calls: list[dict], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "chat_max_messages_per_hour", 2)
    headers, analysis_id = setup_analysis(client, "c5@example.com")

    assert send(client, headers, analysis_id, "One").status_code == 200
    assert send(client, headers, analysis_id, "Two").status_code == 200
    blocked = send(client, headers, analysis_id, "Three")

    assert blocked.status_code == 429
    assert len(calls) == 2
    stored = client.get(f"/analyses/{analysis_id}/chat", headers=headers).json()["messages"]
    assert len(stored) == 4


@pytest.mark.parametrize("message", ["", "   ", "x" * 1001])
def test_invalid_messages_are_rejected_before_calling_the_model(
    client: TestClient, calls: list[dict], message: str
) -> None:
    headers, analysis_id = setup_analysis(client, f"c6-{len(message)}@example.com")
    assert send(client, headers, analysis_id, message).status_code == 422
    assert calls == []


def test_message_is_trimmed(client: TestClient, calls: list[dict]) -> None:
    headers, analysis_id = setup_analysis(client, "c7@example.com")
    send(client, headers, analysis_id, "   padded question   ")
    assert calls[0]["message"] == "padded question"


def test_other_users_cannot_read_write_or_clear_a_chat(client: TestClient, calls: list[dict]) -> None:
    alice, analysis_id = setup_analysis(client, "alice8@example.com")
    bob = register_and_login(client, "bob8@example.com")
    send(client, alice, analysis_id, "Private question")

    assert client.get(f"/analyses/{analysis_id}/chat", headers=bob).status_code == 404
    assert send(client, bob, analysis_id, "Hi").status_code == 404
    assert client.delete(f"/analyses/{analysis_id}/chat", headers=bob).status_code == 404
    assert client.get(f"/analyses/{analysis_id}/chat").status_code == 401
    assert len(calls) == 1


def test_clearing_the_conversation(client: TestClient, calls: list[dict]) -> None:
    headers, analysis_id = setup_analysis(client, "c9@example.com")
    send(client, headers, analysis_id, "Hello there")

    assert client.delete(f"/analyses/{analysis_id}/chat", headers=headers).status_code == 204
    assert client.get(f"/analyses/{analysis_id}/chat", headers=headers).json()["messages"] == []


def test_deleting_an_analysis_deletes_its_chat(client: TestClient, calls: list[dict]) -> None:
    from app.models.chat_message import ChatMessage
    from tests.conftest import TestingSessionLocal

    headers, analysis_id = setup_analysis(client, "c10@example.com")
    send(client, headers, analysis_id, "Hello there")
    client.delete(f"/analyses/{analysis_id}", headers=headers)

    with TestingSessionLocal() as db:
        assert db.query(ChatMessage).count() == 0

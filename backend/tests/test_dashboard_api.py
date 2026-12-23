from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from tests.test_analyses_api import (
    BACKEND_JD,
    UNRELATED_JD,
    analyze,
    register_and_login,
    upload_resume,
)


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def test_dashboard_requires_authentication(client: TestClient) -> None:
    assert client.get("/dashboard").status_code == 401


def test_dashboard_for_new_user_is_empty(client: TestClient) -> None:
    headers = register_and_login(client, "d0@example.com")
    body = client.get("/dashboard", headers=headers).json()

    assert body["stats"] == {
        "analyses_count": 0,
        "resumes_count": 0,
        "average_score": None,
        "best_score": None,
        "recommendations_count": 0,
    }
    assert body["latest"] is None
    assert body["analyses"] == []
    assert body["trend"] == []
    assert body["recent_activity"] == []


def test_dashboard_aggregates_saved_analyses(client: TestClient) -> None:
    headers = register_and_login(client, "d1@example.com")
    resume_id = upload_resume(client, headers)
    relevant = analyze(client, headers, resume_id, BACKEND_JD).json()
    unrelated = analyze(client, headers, resume_id, UNRELATED_JD).json()

    body = client.get("/dashboard", headers=headers).json()

    scores = [relevant["overall_score"], unrelated["overall_score"]]
    assert body["stats"]["analyses_count"] == 2
    assert body["stats"]["resumes_count"] == 1
    assert body["stats"]["best_score"] == max(scores)
    assert body["stats"]["average_score"] == pytest.approx(sum(scores) / 2, abs=0.05)

    assert body["latest"]["id"] == unrelated["id"]
    assert [point["id"] for point in body["trend"]] == [relevant["id"], unrelated["id"]]
    assert [row["id"] for row in body["analyses"]] == [unrelated["id"], relevant["id"]]

    relevant_row = next(r for r in body["analyses"] if r["id"] == relevant["id"])
    breakdown = relevant["breakdown"]
    assert relevant_row["matched_count"] == len(breakdown["matched_skills"])
    assert relevant_row["missing_count"] == len(breakdown["missing_skills"])
    assert relevant_row["resume_filename"] == "resume.pdf"
    assert relevant_row["has_recommendations"] is False

    kubernetes = next(s for s in body["top_missing_skills"] if s["skill"] == "Kubernetes")
    assert kubernetes["count"] == 1
    python = next(s for s in body["top_required_skills"] if s["skill"] == "Python")
    assert (python["have"], python["missing"]) == (1, 0)

    assert body["resume_performance"][0]["analyses_count"] == 2
    kinds = {item["kind"] for item in body["recent_activity"]}
    assert kinds == {"analysis", "resume"}


def test_potential_gain_matches_scoring_formula(client: TestClient) -> None:
    headers = register_and_login(client, "d2@example.com")
    resume_id = upload_resume(client, headers)
    analysis = analyze(client, headers, resume_id, BACKEND_JD).json()
    components = analysis["breakdown"]["components"]

    expected = 100 * (
        components["skill_coverage"]["weight"]
        + components["semantic_similarity"]["weight"] * components["semantic_similarity"]["normalized"]
    ) - analysis["overall_score"]

    latest = client.get("/dashboard", headers=headers).json()["latest"]
    assert latest["potential_gain"] == pytest.approx(expected, abs=0.11)
    assert latest["potential_gain"] > 0


def test_potential_gain_is_null_when_job_has_no_known_skills(client: TestClient) -> None:
    headers = register_and_login(client, "d3@example.com")
    resume_id = upload_resume(client, headers)
    analyze(client, headers, resume_id, UNRELATED_JD)

    latest = client.get("/dashboard", headers=headers).json()["latest"]
    assert latest["potential_gain"] is None
    assert latest["skill_coverage"] is None


def test_dashboard_only_shows_own_data(client: TestClient) -> None:
    alice = register_and_login(client, "alice5@example.com")
    bob = register_and_login(client, "bob5@example.com")
    resume_id = upload_resume(client, alice)
    analyze(client, alice, resume_id, BACKEND_JD)

    bob_body = client.get("/dashboard", headers=bob).json()
    assert bob_body["stats"]["analyses_count"] == 0
    assert bob_body["analyses"] == []
    assert bob_body["resume_performance"] == []

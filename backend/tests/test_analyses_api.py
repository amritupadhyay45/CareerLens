from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from tests.test_resume_parser import SAMPLE_RESUME_TEXT, build_pdf

BACKEND_JD = """Backend Engineer
We are looking for an engineer to build REST APIs with Python and FastAPI.
You will design PostgreSQL schemas and write SQLAlchemy models.
Experience with Docker, Kubernetes and CI/CD pipelines is required.
Familiarity with AWS is a plus."""

UNRELATED_JD = """Head Pastry Chef
We need a creative chef to bake sourdough bread, croissants and cakes daily.
You will manage the kitchen team, order flour and butter, and design seasonal desserts
for our bakery while keeping the ovens and workspace clean."""


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def register_and_login(client: TestClient, email: str) -> dict:
    client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Jane Doe"},
    )
    token = client.post(
        "/auth/login", data={"username": email, "password": "supersecret123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def upload_resume(client: TestClient, headers: dict) -> str:
    response = client.post(
        "/resumes/upload",
        headers=headers,
        files={"file": ("resume.pdf", build_pdf(SAMPLE_RESUME_TEXT), "application/pdf")},
    )
    assert response.status_code == 201
    return response.json()["id"]


def analyze(client: TestClient, headers: dict, resume_id: str, jd: str):
    return client.post(
        "/analyses",
        headers=headers,
        json={"resume_id": resume_id, "job_title": "Role", "job_description": jd},
    )


def test_analysis_explains_matched_and_missing_skills(client: TestClient) -> None:
    headers = register_and_login(client, "a1@example.com")
    resume_id = upload_resume(client, headers)

    response = analyze(client, headers, resume_id, BACKEND_JD)
    assert response.status_code == 201
    body = response.json()
    breakdown = body["breakdown"]

    assert 0 <= body["overall_score"] <= 100
    assert {"Python", "FastAPI", "PostgreSQL", "Docker"} <= set(breakdown["matched_skills"])
    assert "Kubernetes" in breakdown["missing_skills"]
    assert breakdown["components"]["skill_coverage"]["required_count"] == len(
        breakdown["matched_skills"]
    ) + len(breakdown["missing_skills"])
    assert len(breakdown["top_matching_passages"]) > 0


def test_relevant_job_scores_higher_than_unrelated_job(client: TestClient) -> None:
    headers = register_and_login(client, "a2@example.com")
    resume_id = upload_resume(client, headers)

    relevant = analyze(client, headers, resume_id, BACKEND_JD).json()
    unrelated = analyze(client, headers, resume_id, UNRELATED_JD).json()

    assert relevant["overall_score"] > unrelated["overall_score"]
    assert unrelated["breakdown"]["components"]["skill_coverage"]["value"] is None
    assert unrelated["breakdown"]["notes"]


def test_analysis_rejects_short_job_description(client: TestClient) -> None:
    headers = register_and_login(client, "a3@example.com")
    resume_id = upload_resume(client, headers)
    assert analyze(client, headers, resume_id, "too short").status_code == 422


def test_analysis_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/analyses",
        json={
            "resume_id": "00000000-0000-0000-0000-000000000000",
            "job_description": BACKEND_JD,
        },
    )
    assert response.status_code == 401


def test_cannot_analyze_another_users_resume(client: TestClient) -> None:
    alice = register_and_login(client, "alice3@example.com")
    bob = register_and_login(client, "bob3@example.com")
    resume_id = upload_resume(client, alice)

    assert analyze(client, bob, resume_id, BACKEND_JD).status_code == 404


def test_list_get_and_delete_analysis(client: TestClient) -> None:
    headers = register_and_login(client, "a4@example.com")
    resume_id = upload_resume(client, headers)
    analysis_id = analyze(client, headers, resume_id, BACKEND_JD).json()["id"]

    listed = client.get("/analyses", headers=headers).json()
    assert [a["id"] for a in listed] == [analysis_id]

    assert client.get(f"/analyses/{analysis_id}", headers=headers).status_code == 200
    assert client.delete(f"/analyses/{analysis_id}", headers=headers).status_code == 204
    assert client.get(f"/analyses/{analysis_id}", headers=headers).status_code == 404


FAKE_RECOMMENDATIONS = {
    "model": "fake-model",
    "usage": {"prompt_tokens": 1, "output_tokens": 1, "estimated_input_tokens": 1},
    "content": {"summary": "ok", "skill_gap_explanations": [], "resume_improvements": []},
}


def test_recommendations_are_generated_and_persisted(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import llm_service

    captured = {}

    def fake_generate(**kwargs: object) -> dict:
        captured.update(kwargs)
        return FAKE_RECOMMENDATIONS

    monkeypatch.setattr(llm_service, "generate_recommendations", fake_generate)
    headers = register_and_login(client, "r1@example.com")
    resume_id = upload_resume(client, headers)
    analysis_id = analyze(client, headers, resume_id, BACKEND_JD).json()["id"]

    response = client.post(f"/analyses/{analysis_id}/recommendations", headers=headers)
    assert response.status_code == 200
    assert response.json()["recommendations"]["content"]["summary"] == "ok"
    assert "Jane Doe" in captured["resume_text"]
    assert "Kubernetes" in captured["analysis"]["missing_skills"]

    stored = client.get(f"/analyses/{analysis_id}", headers=headers).json()
    assert stored["recommendations"]["model"] == "fake-model"


@pytest.mark.parametrize(
    ("error_name", "expected_status"),
    [
        ("LLMNotConfiguredError", 503),
        ("LLMUnavailableError", 503),
        ("LLMResponseError", 502),
    ],
)
def test_recommendation_errors_map_to_http_status(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    error_name: str,
    expected_status: int,
) -> None:
    from app.services import llm_service

    def failing(**_kwargs: object) -> dict:
        raise getattr(llm_service, error_name)("secret provider detail")

    monkeypatch.setattr(llm_service, "generate_recommendations", failing)
    headers = register_and_login(client, f"r-{error_name}@example.com")
    resume_id = upload_resume(client, headers)
    analysis_id = analyze(client, headers, resume_id, BACKEND_JD).json()["id"]

    response = client.post(f"/analyses/{analysis_id}/recommendations", headers=headers)
    assert response.status_code == expected_status
    assert "secret provider detail" not in response.text

    still_there = client.get(f"/analyses/{analysis_id}", headers=headers).json()
    assert still_there["recommendations"] is None
    assert still_there["overall_score"] >= 0


def test_cannot_generate_recommendations_for_another_users_analysis(
    client: TestClient,
) -> None:
    alice = register_and_login(client, "alice4@example.com")
    bob = register_and_login(client, "bob4@example.com")
    resume_id = upload_resume(client, alice)
    analysis_id = analyze(client, alice, resume_id, BACKEND_JD).json()["id"]

    response = client.post(f"/analyses/{analysis_id}/recommendations", headers=bob)
    assert response.status_code == 404


def test_analysis_includes_insights(client: TestClient) -> None:
    headers = register_and_login(client, "i1@example.com")
    resume_id = upload_resume(client, headers)

    insights = analyze(client, headers, resume_id, BACKEND_JD).json()["breakdown"]["insights"]

    assert {row["skill"] for row in insights["skill_table"]} >= {"Python", "Kubernetes"}
    assert insights["skill_split"]["missing"] >= 1
    assert insights["experience"]["resume_years"] is not None
    assert insights["job_highlights"], "matched/missing skills should be highlighted"
    assert insights["keywords"]["total"] >= 0


def test_rerun_upgrades_an_analysis_saved_before_insights_existed(
    client: TestClient,
) -> None:
    from app.models.analysis import Analysis
    from tests.conftest import TestingSessionLocal

    headers = register_and_login(client, "i2@example.com")
    resume_id = upload_resume(client, headers)
    created = analyze(client, headers, resume_id, BACKEND_JD).json()

    with TestingSessionLocal() as db:
        row = db.get(Analysis, created["id"])
        legacy = dict(row.breakdown)
        legacy.pop("insights")
        row.breakdown = legacy
        row.recommendations = {"model": "kept", "usage": {}, "content": {}}
        db.commit()

    before = client.get(f"/analyses/{created['id']}", headers=headers).json()
    assert "insights" not in before["breakdown"]

    response = client.post(f"/analyses/{created['id']}/rerun", headers=headers)
    assert response.status_code == 200
    after = response.json()
    assert "insights" in after["breakdown"]
    assert after["overall_score"] == created["overall_score"]
    assert after["recommendations"]["model"] == "kept"


def test_cannot_rerun_another_users_analysis(client: TestClient) -> None:
    alice = register_and_login(client, "alice6@example.com")
    bob = register_and_login(client, "bob6@example.com")
    resume_id = upload_resume(client, alice)
    analysis_id = analyze(client, alice, resume_id, BACKEND_JD).json()["id"]

    assert client.post(f"/analyses/{analysis_id}/rerun", headers=bob).status_code == 404


def test_analysis_uses_the_six_component_score(client: TestClient) -> None:
    headers = register_and_login(client, "s1@example.com")
    resume_id = upload_resume(client, headers)
    body = analyze(client, headers, resume_id, BACKEND_JD).json()
    scoring = body["breakdown"]["scoring"]

    assert scoring["version"] == 2
    assert [c["key"] for c in scoring["components"]] == [
        "keywords", "skills", "experience", "education", "structure", "semantic",
    ]
    assert {c["key"]: c["nominal_weight"] for c in scoring["components"]} == {
        "keywords": 30, "skills": 25, "experience": 20, "education": 10, "structure": 10, "semantic": 5,
    }
    assert body["overall_score"] == scoring["overall"]
    assert sum(c["weight_used"] for c in scoring["components"]) == pytest.approx(100, abs=0.2)
    assert sum(c["points"] for c in scoring["components"]) == pytest.approx(body["overall_score"], abs=0.3)
    # BACKEND_JD states no degree, so education cannot be measured for it.
    education = next(c for c in scoring["components"] if c["key"] == "education")
    assert education["value"] is None and education["weight_used"] == 0.0


def test_an_unrelated_job_does_not_get_a_good_score_from_a_tidy_resume(client: TestClient) -> None:
    headers = register_and_login(client, "s2@example.com")
    resume_id = upload_resume(client, headers)
    relevant = analyze(client, headers, resume_id, BACKEND_JD).json()
    unrelated = analyze(client, headers, resume_id, UNRELATED_JD).json()

    assert unrelated["overall_score"] < 40
    assert relevant["overall_score"] - unrelated["overall_score"] > 15


def test_rerun_moves_an_analysis_saved_with_the_earlier_formula_to_the_new_one(client: TestClient) -> None:
    from app.models.analysis import Analysis
    from tests.conftest import TestingSessionLocal

    headers = register_and_login(client, "s3@example.com")
    resume_id = upload_resume(client, headers)
    created = analyze(client, headers, resume_id, BACKEND_JD).json()

    with TestingSessionLocal() as db:
        row = db.get(Analysis, created["id"])
        legacy = dict(row.breakdown)
        legacy.pop("scoring")
        row.breakdown, row.overall_score = legacy, 12.3
        db.commit()

    before = client.get(f"/analyses/{created['id']}", headers=headers).json()
    assert "scoring" not in before["breakdown"] and before["overall_score"] == 12.3

    after = client.post(f"/analyses/{created['id']}/rerun", headers=headers).json()
    assert after["breakdown"]["scoring"]["version"] == 2
    assert after["overall_score"] == created["overall_score"]


def test_deleting_resume_removes_its_analyses_and_chunks(client: TestClient) -> None:
    headers = register_and_login(client, "a5@example.com")
    resume_id = upload_resume(client, headers)
    analysis_id = analyze(client, headers, resume_id, BACKEND_JD).json()["id"]

    assert client.delete(f"/resumes/{resume_id}", headers=headers).status_code == 204
    assert client.get(f"/analyses/{analysis_id}", headers=headers).status_code == 404

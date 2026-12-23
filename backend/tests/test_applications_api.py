from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from tests.test_analyses_api import BACKEND_JD, analyze, register_and_login, upload_resume


@pytest.fixture(autouse=True)
def _isolate_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def make(client: TestClient, headers: dict, **fields: object):
    body = {"company": "Acme Corp", "role_title": "Backend Intern", **fields}
    return client.post("/applications", headers=headers, json=body)


def test_create_with_minimal_fields_uses_sensible_defaults(client: TestClient) -> None:
    headers = register_and_login(client, "ap1@example.com")
    response = make(client, headers)

    assert response.status_code == 201
    body = response.json()
    assert (body["company"], body["role_title"], body["status"]) == ("Acme Corp", "Backend Intern", "saved")
    assert body["job_url"] is None and body["notes"] == "" and body["applied_on"] is None
    assert body["analysis_id"] is None and body["analysis_score"] is None


def test_text_is_trimmed(client: TestClient) -> None:
    headers = register_and_login(client, "ap2@example.com")
    body = make(client, headers, company="  Acme  ", role_title="  Dev ", notes="  hi  ").json()
    assert (body["company"], body["role_title"], body["notes"]) == ("Acme", "Dev", "hi")


@pytest.mark.parametrize(
    "fields",
    [
        {"company": ""},
        {"company": "   "},
        {"company": "x" * 151},
        {"role_title": ""},
        {"status": "hired"},
        {"notes": "x" * 5001},
        {"applied_on": "not-a-date"},
        {"analysis_id": "nope"},
    ],
)
def test_invalid_input_is_rejected(client: TestClient, fields: dict) -> None:
    headers = register_and_login(client, f"ap3-{abs(hash(str(fields)))}@example.com")
    assert make(client, headers, **fields).status_code == 422


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://example.com/job",
        "example.com/job",
        "//example.com",
        "https://",
        "https://exa mple.com",
    ],
)
def test_job_links_must_be_real_http_urls(client: TestClient, url: str) -> None:
    headers = register_and_login(client, f"ap4-{abs(hash(url))}@example.com")
    assert make(client, headers, job_url=url).status_code == 422


def test_valid_job_links_are_kept_and_blank_becomes_none(client: TestClient) -> None:
    headers = register_and_login(client, "ap5@example.com")
    assert make(client, headers, job_url=" https://example.com/jobs/1?x=1 ").json()["job_url"] == (
        "https://example.com/jobs/1?x=1"
    )
    assert make(client, headers, job_url="http://example.com").status_code == 201
    assert make(client, headers, job_url="   ").json()["job_url"] is None


def test_created_as_applied_gets_todays_date_unless_given(client: TestClient) -> None:
    headers = register_and_login(client, "ap6@example.com")
    assert make(client, headers, status="applied").json()["applied_on"] == date.today().isoformat()
    explicit = make(client, headers, status="applied", applied_on="2026-01-05").json()
    assert explicit["applied_on"] == "2026-01-05"


def test_list_is_filterable_ordered_and_private(client: TestClient) -> None:
    alice = register_and_login(client, "alice10@example.com")
    bob = register_and_login(client, "bob10@example.com")
    first = make(client, alice, company="First").json()
    make(client, alice, company="Second", status="interview")
    make(client, bob, company="Bob only")

    everything = client.get("/applications", headers=alice).json()
    assert [a["company"] for a in everything] == ["Second", "First"]
    assert [a["company"] for a in client.get("/applications?status=saved", headers=alice).json()] == ["First"]
    assert client.get("/applications?status=nonsense", headers=alice).status_code == 422

    client.patch(f"/applications/{first['id']}", headers=alice, json={"notes": "touched"})
    assert [a["company"] for a in client.get("/applications", headers=alice).json()] == ["First", "Second"]


def test_patch_changes_only_the_fields_sent(client: TestClient) -> None:
    headers = register_and_login(client, "ap7@example.com")
    created = make(client, headers, notes="keep me", job_url="https://example.com/a").json()

    updated = client.patch(
        f"/applications/{created['id']}", headers=headers, json={"company": "New Co"}
    ).json()

    assert updated["company"] == "New Co"
    assert (updated["notes"], updated["job_url"], updated["status"]) == (
        "keep me", "https://example.com/a", "saved"
    )


def test_optional_fields_can_be_cleared_with_null(client: TestClient) -> None:
    headers = register_and_login(client, "ap8@example.com")
    created = make(client, headers, job_url="https://example.com/a", applied_on="2026-02-01").json()

    cleared = client.patch(
        f"/applications/{created['id']}", headers=headers, json={"job_url": None, "applied_on": None}
    ).json()
    assert cleared["job_url"] is None and cleared["applied_on"] is None


@pytest.mark.parametrize("field", ["company", "role_title", "status", "notes"])
def test_required_fields_cannot_be_set_to_null(client: TestClient, field: str) -> None:
    headers = register_and_login(client, f"ap9-{field}@example.com")
    created = make(client, headers).json()
    assert client.patch(f"/applications/{created['id']}", headers=headers, json={field: None}).status_code == 422


def test_moving_to_applied_sets_the_date_once(client: TestClient) -> None:
    headers = register_and_login(client, "ap11@example.com")
    created = make(client, headers).json()
    path = f"/applications/{created['id']}"

    applied = client.patch(path, headers=headers, json={"status": "applied"}).json()
    assert applied["applied_on"] == date.today().isoformat()

    client.patch(path, headers=headers, json={"applied_on": "2026-03-03"})
    client.patch(path, headers=headers, json={"status": "saved"})
    again = client.patch(path, headers=headers, json={"status": "applied"}).json()
    assert again["applied_on"] == "2026-03-03", "an existing applied date must not be overwritten"


def test_status_changed_at_moves_only_when_the_status_changes(client: TestClient) -> None:
    headers = register_and_login(client, "ap12@example.com")
    created = make(client, headers).json()
    path = f"/applications/{created['id']}"

    same = client.patch(path, headers=headers, json={"notes": "just a note"}).json()
    assert same["status_changed_at"] == created["status_changed_at"]

    moved = client.patch(path, headers=headers, json={"status": "interview"}).json()
    assert moved["status_changed_at"] > created["status_changed_at"]

    repeated = client.patch(path, headers=headers, json={"status": "interview"}).json()
    assert repeated["status_changed_at"] == moved["status_changed_at"]


def test_linking_an_analysis_shows_its_title_and_score(client: TestClient) -> None:
    headers = register_and_login(client, "ap13@example.com")
    resume_id = upload_resume(client, headers)
    analysis = analyze(client, headers, resume_id, BACKEND_JD).json()

    created = make(client, headers, analysis_id=analysis["id"]).json()
    assert created["analysis_id"] == analysis["id"]
    assert created["analysis_score"] == analysis["overall_score"]
    assert created["analysis_title"] == "Role"

    assert client.get("/applications", headers=headers).json()[0]["analysis_score"] == analysis["overall_score"]


def test_cannot_link_someone_elses_analysis(client: TestClient) -> None:
    alice = register_and_login(client, "alice11@example.com")
    bob = register_and_login(client, "bob11@example.com")
    analysis_id = analyze(client, alice, upload_resume(client, alice), BACKEND_JD).json()["id"]

    assert make(client, bob, analysis_id=analysis_id).status_code == 404
    mine = make(client, bob).json()
    assert client.patch(
        f"/applications/{mine['id']}", headers=bob, json={"analysis_id": analysis_id}
    ).status_code == 404


def test_deleting_an_analysis_keeps_the_application_but_unlinks_it(client: TestClient) -> None:
    headers = register_and_login(client, "ap14@example.com")
    analysis_id = analyze(client, headers, upload_resume(client, headers), BACKEND_JD).json()["id"]
    created = make(client, headers, analysis_id=analysis_id).json()

    client.delete(f"/analyses/{analysis_id}", headers=headers)

    after = client.get(f"/applications/{created['id']}", headers=headers).json()
    assert after["company"] == "Acme Corp"
    assert after["analysis_id"] is None and after["analysis_score"] is None


def test_other_users_cannot_read_change_or_delete_it(client: TestClient) -> None:
    alice = register_and_login(client, "alice12@example.com")
    bob = register_and_login(client, "bob12@example.com")
    path = f"/applications/{make(client, alice).json()['id']}"

    assert client.get(path, headers=bob).status_code == 404
    assert client.patch(path, headers=bob, json={"notes": "hacked"}).status_code == 404
    assert client.delete(path, headers=bob).status_code == 404
    assert client.get(path).status_code == 401
    assert client.get("/applications").status_code == 401
    assert client.post("/applications", json={"company": "x", "role_title": "y"}).status_code == 401
    assert client.get(path, headers=alice).json()["notes"] == ""


def test_delete_removes_it(client: TestClient) -> None:
    headers = register_and_login(client, "ap15@example.com")
    path = f"/applications/{make(client, headers).json()['id']}"
    assert client.delete(path, headers=headers).status_code == 204
    assert client.get(path, headers=headers).status_code == 404


def test_each_user_has_a_cap_on_tracked_applications(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_applications_per_user", 2)
    headers = register_and_login(client, "ap16@example.com")
    other = register_and_login(client, "ap17@example.com")

    assert make(client, headers).status_code == 201
    assert make(client, headers).status_code == 201
    assert make(client, headers).status_code == 409
    assert make(client, other).status_code == 201, "the cap is per user"


def test_dashboard_reports_the_pipeline_counts(client: TestClient) -> None:
    headers = register_and_login(client, "ap18@example.com")
    assert client.get("/dashboard", headers=headers).json()["applications"] == {
        "total": 0,
        "by_status": {"saved": 0, "applied": 0, "interview": 0, "offer": 0, "rejected": 0},
    }

    make(client, headers)
    make(client, headers, status="applied")
    make(client, headers, status="applied")
    make(client, headers, status="offer")

    pipeline = client.get("/dashboard", headers=headers).json()["applications"]
    assert pipeline["total"] == 4
    assert pipeline["by_status"] == {"saved": 1, "applied": 2, "interview": 0, "offer": 1, "rejected": 0}

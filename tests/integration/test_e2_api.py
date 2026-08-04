"""S13 E2: project import, audit, review API coverage (real service layer).

Uses build_product_harness (real ProductServices + FastAPI app + TestClient).
The example project is copied into a temp workspace so the audit scans real
files with the offline deterministic validators (no model, no network).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.product_helpers import build_product_harness

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "examples" / "aes-demo-project"


@pytest.fixture()
def harness(tmp_path: Path):
    return build_product_harness(tmp_path / "install")


@pytest.fixture()
def client(harness):
    with TestClient(harness["app"]) as test_client:
        test_client.post(
            "/api/v1/session/bootstrap",
            headers={"Origin": "http://testserver"},
            json={},
        )
        yield test_client


@pytest.fixture()
def authed(client):
    csrf = client.cookies.get("aes_csrf", "")

    def post(path: str, payload: dict):
        return client.post(
            path,
            json=payload,
            headers={"x-csrf-token": csrf, "Origin": "http://testserver"},
        )

    def delete(path: str):
        return client.delete(
            path,
            headers={"x-csrf-token": csrf, "Origin": "http://testserver"},
        )

    return {"post": post, "delete": delete, "csrf": csrf, "client": client}


@pytest.fixture()
def ready(harness, authed, client, tmp_path: Path) -> dict:
    """Set up workspace + copy the demo project; returns a helper dict."""
    assert authed["post"]("/api/v1/setup/run", {}).status_code == 200
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
    return {"demo": demo, "authed": authed, "client": client}


# ---------------------------------------------------------------- dashboard / workspace


def test_dashboard_reports_workspace_and_counts(harness, authed) -> None:
    resp = authed["client"].get("/api/v1/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["product_version"] == "1.0.0-rc.4"
    assert data["workspace_status"] in ("READY", "SETUP_REQUIRED")
    assert "project_count" in data
    assert "pending_reviews" in data
    assert data["launcher_log_path"].endswith("launcher.log")
    assert data["backend_log_path"].endswith("backend.log")


# ---------------------------------------------------------------- project import


def test_import_project_success(ready) -> None:
    authed = ready["authed"]
    resp = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])})
    assert resp.status_code == 200
    project = resp.json()["project"]
    assert project["project_id"]
    assert project["name"] == ready["demo"].name
    assert project["path"]


def test_import_duplicate_conflict(ready) -> None:
    authed = ready["authed"]
    path = str(ready["demo"])
    assert authed["post"]("/api/v1/projects/import", {"path": path}).status_code == 200
    resp = authed["post"]("/api/v1/projects/import", {"path": path})
    assert resp.status_code == 409
    assert resp.json()["code"] == "PROJECT_ALREADY_IMPORTED"


def test_import_nonexistent_path(ready) -> None:
    resp = ready["authed"]["post"](
        "/api/v1/projects/import", {"path": str(ready["demo"] / "nope")}
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "PROJECT_PATH_NOT_FOUND"


def test_import_path_is_file(ready) -> None:
    file_path = ready["demo"] / "pyproject.toml"
    resp = ready["authed"]["post"]("/api/v1/projects/import", {"path": str(file_path)})
    assert resp.status_code == 400
    assert resp.json()["code"] == "PROJECT_PATH_NOT_DIR"


def test_import_forbidden_home(ready) -> None:
    resp = ready["authed"]["post"]("/api/v1/projects/import", {"path": str(Path.home())})
    assert resp.status_code == 400
    assert resp.json()["code"] == "PROJECT_PATH_FORBIDDEN"


def test_import_rejects_aes_data_dir(harness, ready) -> None:
    data_dir = harness["services"].dirs.data
    resp = ready["authed"]["post"]("/api/v1/projects/import", {"path": str(data_dir)})
    assert resp.status_code == 400
    assert resp.json()["code"] == "PROJECT_PATH_AES_DATA"


def test_import_missing_path_argument(ready) -> None:
    resp = ready["authed"]["post"]("/api/v1/projects/import", {"path": ""})
    assert resp.status_code == 400
    assert resp.json()["code"] == "PROJECT_PATH_REQUIRED"


# ---------------------------------------------------------------- project list / detail


def test_project_list_and_detail(ready) -> None:
    authed = ready["authed"]
    pid = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])}).json()[
        "project"
    ]["project_id"]
    listed = authed["client"].get("/api/v1/projects").json()["projects"]
    assert any(item["project_id"] == pid for item in listed)
    detail = authed["client"].get(f"/api/v1/projects/{pid}").json()["project"]
    assert detail["project_id"] == pid
    assert detail["detected_stack"]  # Python detected for the demo
    assert detail["last_audit"] is None


def test_project_detail_unknown_404(ready) -> None:
    resp = ready["authed"]["client"].get("/api/v1/projects/UNKNOWN")
    assert resp.status_code == 404
    assert resp.json()["code"] == "PROJECT_NOT_FOUND"


def test_remove_project_keeps_source(ready) -> None:
    authed = ready["authed"]
    pid = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])}).json()[
        "project"
    ]["project_id"]
    source = ready["demo"]
    assert source.is_dir()
    resp = authed["delete"](f"/api/v1/projects/{pid}")
    assert resp.status_code == 200
    assert resp.json()["removed"] is True
    assert source.is_dir(), "removing a project record must not delete the source"


# ---------------------------------------------------------------- audit


def test_create_audit_and_link_to_project(ready) -> None:
    authed = ready["authed"]
    pid = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])}).json()[
        "project"
    ]["project_id"]
    resp = authed["post"]("/api/v1/audits", {"project_id": pid})
    assert resp.status_code == 200
    audit = resp.json()["audit"]
    assert audit["audit_id"].startswith("AUD-")
    assert audit["project_id"] == pid
    assert audit["score"]["overall_status"] in ("PASSED", "REVIEW_REQUIRED", "FAILED")
    assert len(audit["findings"]) > 0


def test_audit_get_and_list(ready) -> None:
    authed = ready["authed"]
    pid = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])}).json()[
        "project"
    ]["project_id"]
    aid = authed["post"]("/api/v1/audits", {"project_id": pid}).json()["audit"]["audit_id"]
    detail = authed["client"].get(f"/api/v1/audits/{aid}").json()["audit"]
    assert detail["audit_id"] == aid
    assert detail["findings"]
    listed = authed["client"].get(f"/api/v1/audits?project_id={pid}").json()["audits"]
    assert any(item["audit_id"] == aid for item in listed)


def test_audit_unknown_404(ready) -> None:
    resp = ready["authed"]["client"].get("/api/v1/audits/UNKNOWN")
    assert resp.status_code == 404
    assert resp.json()["code"] == "AUDIT_NOT_FOUND"


# ---------------------------------------------------------------- review


def _import_and_audit(ready) -> tuple[str, str]:
    authed = ready["authed"]
    pid = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"])}).json()[
        "project"
    ]["project_id"]
    aid = authed["post"]("/api/v1/audits", {"project_id": pid}).json()["audit"]["audit_id"]
    return pid, aid


def test_review_detail_lists_findings_and_actions(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    assert review["audit_id"] == aid
    assert review["findings"]
    actionable = [f for f in review["findings"] if f["requires_action"]]
    assert review["total_requires_action"] == len(actionable)
    assert review["pending_review"] == len(actionable)
    first = actionable[0]
    assert first["title"]
    assert first["severity"]
    assert "description" in first
    assert "evidence" in first


def test_review_approve_reduces_pending(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    finding = next(f for f in review["findings"] if f["requires_action"])
    resp = authed["post"](
        f"/api/v1/audits/{aid}/review",
        {"finding_id": finding["finding_id"], "decision": "APPROVED", "note": "ok"},
    )
    assert resp.status_code == 200
    after = resp.json()["review"]
    assert after["reviewed_count"] == 1
    assert after["pending_review"] == review["pending_review"] - 1


def test_review_reject_works(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    finding = next(f for f in review["findings"] if f["requires_action"])
    resp = authed["post"](
        f"/api/v1/audits/{aid}/review",
        {"finding_id": finding["finding_id"], "decision": "REJECTED", "note": "false positive"},
    )
    assert resp.status_code == 200
    assert resp.json()["decision"]["decision"] == "REJECTED"


def test_review_duplicate_submission_is_idempotent(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    finding = next(f for f in review["findings"] if f["requires_action"])
    payload = {"finding_id": finding["finding_id"], "decision": "APPROVED", "note": "first"}
    first = authed["post"](
        f"/api/v1/audits/{aid}/review", payload
    ).json()
    second = authed["post"](
        f"/api/v1/audits/{aid}/review", payload
    ).json()
    assert first["review"]["reviewed_count"] == 1
    assert second["review"]["reviewed_count"] == 1  # not double counted


def test_review_invalid_decision(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    finding = next(f for f in review["findings"] if f["requires_action"])
    resp = authed["post"](
        f"/api/v1/audits/{aid}/review",
        {"finding_id": finding["finding_id"], "decision": "MAYBE"},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "INVALID_REVIEW_DECISION"


def test_review_rejects_non_actionable_finding(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    non_actionable = next(
        (f for f in review["findings"] if not f["requires_action"]), None
    )
    if non_actionable is None:
        pytest.skip("no non-actionable finding in this audit")
    resp = authed["post"](
        f"/api/v1/audits/{aid}/review",
        {"finding_id": non_actionable["finding_id"], "decision": "APPROVED"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "FINDING_NOT_REVIEWABLE"


def test_pending_review_never_negative(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    review = authed["client"].get(f"/api/v1/audits/{aid}/review").json()["review"]
    assert review["pending_review"] >= 0
    assert review["pending_review"] <= review["total_requires_action"]


def test_refresh_keeps_project_identity_for_manifestless(ready, tmp_path: Path) -> None:
    # A project WITHOUT a manifest derives its id from a content fingerprint,
    # so changing a file would change the id unless refresh passes the stored
    # identity through. This is the regression the declared_project_id fix
    # targets.
    authed = ready["authed"]
    project = tmp_path / "manifestless"
    project.mkdir()
    (project / "agent.py").write_text("def run(): return 1\n", encoding="utf-8")
    pid = authed["post"]("/api/v1/projects/import", {"path": str(project)}).json()[
        "project"
    ]["project_id"]
    # Change the content fingerprint between import and refresh.
    (project / "agent.py").write_text("def run(): return 2\n# changed\n", encoding="utf-8")
    refreshed = authed["post"](f"/api/v1/projects/{pid}/refresh", {}).json()["project"]
    assert refreshed["project_id"] == pid
    listed = authed["client"].get("/api/v1/projects").json()["projects"]
    assert len(listed) == 1, "refresh must not create a phantom duplicate project"


def test_import_duplicate_case_insensitive(harness, ready) -> None:
    # Seed a project row with deliberately mixed-case root_path (legacy rows
    # may hold non-canonical casing) and assert the lookup is case-insensitive.
    from aes_inspector.storage.repository import InspectorRepository

    repo = InspectorRepository(harness["services"].validator.handle)
    repo.upsert_project(
        "PRJ-CASE-TEST",
        name="case-test",
        root_ref="case-test",
        root_path=r"C:\Users\Me\MyProj",
    )
    found = repo.get_project_by_path(r"c:\users\me\myproj")
    assert found is not None
    assert found["project_id"] == "PRJ-CASE-TEST"


def test_review_unknown_finding(ready) -> None:
    authed = ready["authed"]
    _pid, aid = _import_and_audit(ready)
    resp = authed["post"](
        f"/api/v1/audits/{aid}/review",
        {"finding_id": "NOPE", "decision": "APPROVED"},
    )
    assert resp.status_code == 404
    assert resp.json()["code"] == "FINDING_NOT_FOUND"


# ---------------------------------------------------------------- persistence & errors


def test_review_persists_across_restart(tmp_path: Path) -> None:
    import json

    install = tmp_path / "install"
    harness = build_product_harness(install)
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)

    with TestClient(harness["app"]) as client:
        client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        csrf = client.cookies.get("aes_csrf", "")
        h = {"x-csrf-token": csrf, "Origin": "http://testserver"}
        client.post("/api/v1/setup/run", json={}, headers=h)
        pid = client.post("/api/v1/projects/import", json={"path": str(demo)}, headers=h).json()[
            "project"
        ]["project_id"]
        aid = client.post("/api/v1/audits", json={"project_id": pid}, headers=h).json()["audit"][
            "audit_id"
        ]
        review = client.get(f"/api/v1/audits/{aid}/review").json()["review"]
        finding = next(f for f in review["findings"] if f["requires_action"])
        client.post(
            f"/api/v1/audits/{aid}/review",
            json={"finding_id": finding["finding_id"], "decision": "APPROVED", "note": "persist"},
            headers=h,
        )

    # Restart: rebuild the services against the SAME SQLite file.
    harness2 = build_product_harness(install)
    with TestClient(harness2["app"]) as client:
        client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        review = client.get(f"/api/v1/audits/{aid}/review").json()["review"]
        decision = next(
            (f["decision"] for f in review["findings"] if f["finding_id"] == finding["finding_id"]),
            None,
        )
        assert decision == "APPROVED", "review decision must survive a restart"
        assert json.dumps(review)  # serializable


def test_error_responses_do_not_leak_traceback(ready) -> None:
    authed = ready["authed"]
    resp = authed["post"]("/api/v1/projects/import", {"path": str(ready["demo"] / "nope")})
    body = resp.text
    assert "Traceback" not in body
    assert "File \"" not in body
    assert resp.json()["error"]

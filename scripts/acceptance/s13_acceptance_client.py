"""Minimal HTTP client for driving the AES E4 artifact (frozen backend).

Real-user-style API operations with session bootstrap + CSRF, against the
packaged backend. Used by the S13 Final Human Acceptance driver.
"""

from __future__ import annotations

import http.cookiejar
import json
import urllib.request
import urllib.error


class AcceptanceError(Exception):
    pass


class ArtifactClient:
    def __init__(self, base: str, origin: str | None = None) -> None:
        self.base = base.rstrip("/")
        self.origin = origin or base
        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._jar)
        )
        self.csrf = ""
        self._bootstrapped = False

    # ------------------------------------------------------------- transport

    def _request(self, method: str, path: str, body: dict | None = None):
        data = None
        headers = {"Origin": self.origin}
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if method in ("POST", "PATCH", "DELETE"):
            headers["x-csrf-token"] = self.csrf
        req = urllib.request.Request(
            self.base + "/api/v1" + path, data=data, headers=headers, method=method
        )
        try:
            with self._opener.open(req) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                return {"_http_error": exc.code, **json.loads(raw)}
            except json.JSONDecodeError:
                return {"_http_error": exc.code, "error": raw[:300]}

    def bootstrap(self) -> None:
        self._request("POST", "/session/bootstrap", body={})
        self.csrf = next(
            (c.value for c in self._jar if c.name == "aes_csrf"), ""
        )
        self._bootstrapped = bool(self.csrf)

    # -------------------------------------------------------------- shortcuts

    def post(self, path: str, body: dict | None = None):
        return self._request("POST", path, body)

    def get(self, path: str):
        return self._request("GET", path)

    def patch(self, path: str, body: dict):
        return self._request("PATCH", path, body)

    def delete(self, path: str):
        return self._request("DELETE", path)

    # ---------------------------------------------------------------- e3 api

    def health(self):
        return self.get("/health")

    def setup(self):
        return self.post("/setup/run", {})

    def dismiss_onboarding(self):
        return self.post("/experience/onboarding/dismiss", {})

    def import_project(self, path: str):
        return self.post("/projects/import", {"path": path})

    def list_projects(self):
        return self.get("/projects")

    # model services
    def list_connections(self):
        return self.get("/e3/model-services")

    def create_connection(self, payload: dict):
        return self.post("/e3/model-services", payload)

    def get_connection(self, cid: str):
        return self.get(f"/e3/model-services/{cid}")

    def patch_connection(self, cid: str, payload: dict):
        return self.patch(f"/e3/model-services/{cid}", payload)

    def copy_connection(self, cid: str):
        return self.post(f"/e3/model-services/{cid}/copy", {})

    def test_connection(self, cid: str):
        return self.post(f"/e3/model-services/{cid}/test", {})

    def set_connection_enabled(self, cid: str, enabled: bool):
        return self.post(f"/e3/model-services/{cid}/enabled", {"enabled": enabled})

    def set_default_connection(self, cid: str):
        return self.post(f"/e3/model-services/{cid}/set-default", {})

    def connection_references(self, cid: str):
        return self.get(f"/e3/model-services/{cid}/references")

    def delete_connection(self, cid: str):
        return self.delete(f"/e3/model-services/{cid}")

    def planning_status(self):
        return self.get("/e3/planning-model/status")

    # execution profiles
    def list_profiles(self):
        return self.get("/e3/execution-profiles")

    def create_profile(self, payload: dict):
        return self.post("/e3/execution-profiles", payload)

    def effective_source(self, profile_id: str):
        return self.get(f"/e3/execution-profiles/{profile_id}/effective-source")

    # tasks / runs
    def create_task(self, project_id: str, title: str, goal: str):
        return self.post(
            "/e3/tasks",
            {"project_id": project_id, "title": title, "goal": goal},
        )

    def get_task(self, task_id: str):
        return self.get(f"/e3/tasks/{task_id}")

    def generate_plan(self, task_id: str, profile_id: str = ""):
        return self.post(f"/e3/tasks/{task_id}/plan", {"execution_profile_id": profile_id})

    def approve_plan(self, task_id: str, plan_id: str):
        return self.post(f"/e3/tasks/{task_id}/plan/{plan_id}/approve", {})

    def start_run(self, task_id: str, profile_id: str):
        return self.post(f"/e3/tasks/{task_id}/run", {"execution_profile_id": profile_id})

    def get_run(self, run_id: str):
        return self.get(f"/e3/runs/{run_id}")

    def decide(self, run_id: str, decision: str, note: str = ""):
        return self.post(f"/e3/runs/{run_id}/decide", {"decision": decision, "note": note})

    # audits / review
    def list_audits(self):
        return self.get("/audits")

    def create_audit(self, project_id: str):
        return self.post("/audits", {"project_id": project_id})

    def get_review(self, audit_id: str):
        return self.get(f"/audits/{audit_id}/review")

    def apply_review_batch(self, audit_id: str, decision: str, opts: dict):
        return self.post(f"/audits/{audit_id}/review/batch", {"decision": decision, **opts})

    def fix_task_draft(self, audit_id: str, finding_ids: list[str], profile_id: str = ""):
        return self.post(
            f"/audits/{audit_id}/fix-task-draft",
            {"finding_ids": finding_ids, "execution_profile_id": profile_id},
        )

    def create_fix_task(self, audit_id: str, finding_ids: list[str], opts: dict | None = None):
        return self.post(
            f"/audits/{audit_id}/fix-task",
            {"finding_ids": finding_ids, **(opts or {})},
        )

    # natural-language project
    def project_generate(self, prompt: str, profile_id: str = ""):
        return self.post("/projects/generate", {"prompt": prompt, "execution_profile_id": profile_id})

    def project_create(self, prompt: str, architecture: dict, target: str, opts: dict | None = None):
        return self.post(
            "/projects/create",
            {"prompt": prompt, "architecture": architecture, "target_path": target, **(opts or {})},
        )

    def project_workspace(self):
        return self.get("/projects/workspace")

    # settings catalog
    def catalog(self):
        return self.get("/settings/catalog")

    def settings(self):
        return self.get("/settings")

    def save_setting(self, key: str, value: str):
        return self.post("/settings/values", {"key": key, "value": value})

    def budget_rules(self):
        return self.get("/e3/budget-rules")

    # execution-profile lifecycle
    def update_profile(self, profile_id: str, payload: dict):
        return self.patch(f"/e3/execution-profiles/{profile_id}", payload)

    def copy_profile(self, profile_id: str):
        return self.post(f"/e3/execution-profiles/{profile_id}/copy", {})

    def set_profile_enabled(self, profile_id: str, enabled: bool):
        return self.post(f"/e3/execution-profiles/{profile_id}/enabled", {"enabled": enabled})

    def delete_profile(self, profile_id: str):
        return self.delete(f"/e3/execution-profiles/{profile_id}")

    def profile_references(self, profile_id: str):
        return self.get(f"/e3/execution-profiles/{profile_id}/references")

    # task lifecycle
    def void_task(self, task_id: str, reason: str = ""):
        return self.post(f"/e3/tasks/{task_id}/void", {"reason": reason, "actor": "acceptance"})

    def archive_task(self, task_id: str):
        return self.post(f"/e3/tasks/{task_id}/archive", {})

    def clone_task(self, task_id: str):
        return self.post(f"/e3/tasks/{task_id}/clone", {})

    def cancel_run(self, run_id: str, reason: str = ""):
        return self.post(f"/e3/runs/{run_id}/cancel", {"reason": reason, "actor": "acceptance"})

    def onboarding(self):
        return self.get("/experience/onboarding")


def wait_health(base: str, timeout: int = 60) -> None:
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            req = urllib.request.Request(base + "/api/v1/health")
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode())
                if data.get("status") == "OK":
                    return
        except Exception:
            pass
        time.sleep(1)
    raise AcceptanceError("backend did not become healthy")


def wait_run(client: ArtifactClient, run_id: str, timeout: int = 300) -> dict:
    import time

    deadline = time.time() + timeout
    terminal = {
        "COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION",
        "BUDGET_EXHAUSTED", "REVIEW_FAILED", "APPROVED", "REJECTED",
    }
    while time.time() < deadline:
        run = client.get_run(run_id).get("run") or {}
        if run.get("status") in terminal:
            return run
        time.sleep(2)
    raise AcceptanceError(f"run {run_id} did not finish in time")

"""MCP Resource providers for the aes:// URI namespace (S11 §11)."""

from __future__ import annotations

import re
from typing import Any, Callable

from aes_mcp.envelope import content_hash
from aes_mcp.errors import NotFoundError
from aes_mcp.model import ResourceSpec
from aes_mcp.services import AesServices


def _json(value: Any) -> dict[str, Any]:
    return {"content": value}


class ResourceRegistry:
    """Resolves aes:// resource URIs to versioned, hashed content."""

    def __init__(self, services: AesServices) -> None:
        self.services = services
        self._routes: list[tuple[re.Pattern[str], Callable[[list[str]], dict[str, Any]], str]] = [
            (
                re.compile(r"^aes://standards/releases/(?P<a>[^/]+)$"),
                lambda m: _json(self._release(m[0])),
                "standards/release",
            ),
            (
                re.compile(r"^aes://standards/rules/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._rule(m[0], m[1])),
                "standards/rule",
            ),
            (
                re.compile(r"^aes://profiles/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._profile(m[0], m[1])),
                "profiles/profile",
            ),
            (
                re.compile(r"^aes://knowledge/atoms/(?P<a>[^/]+)$"),
                lambda m: _json(self._atom(m[0])),
                "knowledge/atom",
            ),
            (
                re.compile(r"^aes://sources/blocks/(?P<a>[^/]+)$"),
                lambda m: _json(self._block(m[0])),
                "sources/block",
            ),
            (
                re.compile(r"^aes://experiments/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._experiment(m[0], m[1])),
                "experiments/version",
            ),
            (
                re.compile(r"^aes://audits/(?P<a>[^/]+)$"),
                lambda m: _json(self._audit(m[0])),
                "audits/audit",
            ),
            (
                re.compile(r"^aes://evaluations/(?P<a>[^/]+)$"),
                lambda m: _json(self._evaluation(m[0])),
                "evaluations/run",
            ),
            (
                re.compile(r"^aes://assurance/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._assurance(m[0], m[1])),
                "assurance/report",
            ),
            (
                re.compile(r"^aes://workflows/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._workflow(m[0], m[1])),
                "workflows/version",
            ),
            (
                re.compile(r"^aes://skills/(?P<a>[^/]+)/(?P<b>[^/]+)$"),
                lambda m: _json(self._skill(m[0], m[1])),
                "skills/skill",
            ),
            (
                re.compile(r"^aes://integration/hosts/(?P<a>[^/]+)$"),
                lambda m: _json(self._host(m[0])),
                "integration/host",
            ),
        ]

    def list(self) -> list[ResourceSpec]:
        return [
            ResourceSpec(
                uri=uri,
                name=name,
                description=f"AES resource of type {name}",
            )
            for uri, name in (
                ("aes://standards/releases/{release}", "standards/release"),
                ("aes://standards/rules/{rule_id}/{version}", "standards/rule"),
                ("aes://profiles/{profile_id}/{version}", "profiles/profile"),
                ("aes://knowledge/atoms/{knowledge_id}", "knowledge/atom"),
                ("aes://sources/blocks/{block_id}", "sources/block"),
                ("aes://experiments/{experiment_id}/{version}", "experiments/version"),
                ("aes://audits/{audit_id}", "audits/audit"),
                ("aes://evaluations/{evaluation_run_id}", "evaluations/run"),
                ("aes://assurance/{audit_id}/{evaluation_run_id}", "assurance/report"),
                ("aes://workflows/{workflow_id}/{version}", "workflows/version"),
                ("aes://skills/{skill_id}/{version}", "skills/skill"),
                ("aes://integration/hosts/{host_id}", "integration/host"),
            )
        ]

    def resolve(self, uri: str) -> dict[str, Any]:
        for pattern, provider, _kind in self._routes:
            match = pattern.match(uri)
            if match:
                payload = provider(list(match.groups()))
                payload["uri"] = uri
                payload["content_hash"] = content_hash(payload)
                return payload
        raise NotFoundError(f"unknown resource uri {uri}")

    def _release(self, release: str) -> dict[str, Any]:
        item = self.services.standards_repository.get_release(release)
        if item is None:
            raise NotFoundError(f"release {release} not found")
        return vars(item)

    def _rule(self, rule_id: str, version: str) -> dict[str, Any]:
        item = self.services.standards_repository.get_rule_version(rule_id, version)
        if item is None:
            raise NotFoundError(f"rule {rule_id}/{version} not found")
        return vars(item)

    def _profile(self, profile_id: str, version: str) -> dict[str, Any]:
        item = self.services.standards_repository.get_profile_version(profile_id, version)
        if item is None:
            raise NotFoundError(f"profile {profile_id}/{version} not found")
        return vars(item)

    def _atom(self, atom_id: str) -> dict[str, Any]:
        item = self.services.knowledge_repository.get_atom(atom_id)
        if item is None:
            raise NotFoundError(f"knowledge atom {atom_id} not found")
        return vars(item)

    def _block(self, block_id: str) -> dict[str, Any]:
        item = self.services.compiler_repository.get_block(block_id)
        if item is None:
            raise NotFoundError(f"source block {block_id} not found")
        return vars(item)

    def _experiment(self, experiment_id: str, version: str) -> dict[str, Any]:
        item = self.services.experiment_repository.get_version(experiment_id)
        if item is None:
            raise NotFoundError(f"experiment {experiment_id} not found")
        return item

    def _audit(self, audit_id: str) -> dict[str, Any]:
        item = self.services.validator_repository.get_audit(audit_id)
        if item is None:
            raise NotFoundError(f"audit {audit_id} not found")
        return item

    def _evaluation(self, run_id: str) -> dict[str, Any]:
        item = self.services.evaluation_repository.get_run(run_id)
        if item is None:
            raise NotFoundError(f"evaluation run {run_id} not found")
        return item

    def _assurance(self, audit_id: str, run_id: str) -> dict[str, Any]:
        audit = self.services.validator_repository.get_audit(audit_id)
        run = self.services.evaluation_repository.get_run(run_id)
        if audit is None or run is None:
            raise NotFoundError("audit or evaluation run not found")
        return {"audit_id": audit_id, "evaluation_run_id": run_id}

    def _workflow(self, workflow_id: str, version: str) -> dict[str, Any]:
        item = self.services.workflow_repository.get_workflow(workflow_id, version)
        if item is None:
            raise NotFoundError(f"workflow {workflow_id} not found")
        return item

    def _skill(self, skill_id: str, version: str) -> dict[str, Any]:
        item = self.services.skill_repository.get_source(skill_id, version)
        if item is None:
            raise NotFoundError(f"skill {skill_id} not found")
        return item

    def _host(self, host_id: str) -> dict[str, Any]:
        backend = self.services.integration_backend
        if backend is None:
            raise NotFoundError("integration backend is not configured")
        return backend.host(host_id)

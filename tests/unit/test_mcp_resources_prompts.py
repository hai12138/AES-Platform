"""S11 unit tests: resource URIs and prompt templates."""

from __future__ import annotations

import pytest

from aes_mcp.errors import InvalidInputError, NotFoundError
from aes_mcp.prompts import PROMPT_SPECS, PromptRegistry
from aes_mcp.resources import ResourceRegistry


def test_all_resource_uri_patterns_present() -> None:
    specs = ResourceRegistry(_StubServices()).list()
    uris = {spec.uri for spec in specs}
    expected = {
        "aes://standards/releases/{release}",
        "aes://standards/rules/{rule_id}/{version}",
        "aes://profiles/{profile_id}/{version}",
        "aes://knowledge/atoms/{knowledge_id}",
        "aes://sources/blocks/{block_id}",
        "aes://experiments/{experiment_id}/{version}",
        "aes://audits/{audit_id}",
        "aes://evaluations/{evaluation_run_id}",
        "aes://assurance/{audit_id}/{evaluation_run_id}",
        "aes://workflows/{workflow_id}/{version}",
        "aes://skills/{skill_id}/{version}",
        "aes://integration/hosts/{host_id}",
    }
    assert uris == expected


def test_resource_unknown_uri_raises() -> None:
    with pytest.raises(NotFoundError):
        ResourceRegistry(_StubServices()).resolve("aes://unknown/x")


def test_all_prompts_registered_and_rendered() -> None:
    registry = PromptRegistry()
    prompt_ids = {spec.prompt_id for spec in PROMPT_SPECS}
    assert prompt_ids == {
        "aes-audit-project", "aes-explain-rule", "aes-review-security",
        "aes-plan-evaluation", "aes-release-gate", "aes-reproduce-experiment",
        "aes-trace-standard",
    }
    rendered = registry.render("aes-explain-rule", {"rule_id": "AES-600-001"})
    assert rendered["messages"][0]["role"] == "user"
    assert "AES-600-001" in rendered["messages"][0]["content"]["text"]
    with pytest.raises(InvalidInputError):
        registry.render("aes-explain-rule", {})
    with pytest.raises(NotFoundError):
        registry.render("nope", {})


def test_prompt_never_overrides_authority() -> None:
    registry = PromptRegistry()
    rendered = registry.render("aes-release-gate", {})
    text = rendered["messages"][0]["content"]["text"]
    assert "ALLOW, BLOCK or REVIEW_REQUIRED" in text
    assert "Never let a total score override" in text


class _StubServices:
    integration_backend = None

    def __getattr__(self, name: str):
        class _Stub:
            def __getattr__(self, key):
                return _Stub()

            def __call__(self, *args, **kwargs):
                return {"ok": True}

        return _Stub()

"""Shared S8 fixture helpers: standards harness + fixture projects."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from aes_standards.model.types import StandardRelease, StandardSnapshot
from aes_standards.model.enums import ReleaseStatus
from aes_standards.storage.repository import StandardsRepository
from aes_validator.audit import AuditService
from aes_validator.storage.repository import ValidatorRepository
from aes_inspector.service import InspectorService
from aes_inspector.storage.repository import InspectorRepository
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head
from tests.fixtures.standards_helpers import build_standards_harness


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def create_test_standard(
    repository: StandardsRepository,
    *,
    release_version: str = "1.0.0",
) -> dict[str, str]:
    """Create a release + immutable snapshot containing every seeded rule."""
    rules = repository.list_rules()
    rule_dicts = [_rule_dict(rule) for rule in rules]
    rule_ids = sorted({rule["rule_id"] for rule in rule_dicts})
    profile_ids = sorted({profile.profile_id for profile in repository.list_profiles()})
    snapshot_hash = _hash("\x1f".join(rule_ids) + "\x1f" + "\x1e".join(profile_ids))
    snapshot_id = "SNAP-" + snapshot_hash[:12].upper()
    snapshot = repository.get_snapshot(snapshot_id)
    if snapshot is None:
        repository.create_snapshot(
            StandardSnapshot(
                snapshot_id=snapshot_id,
                release_version=release_version,
                rules=rule_dicts,
                profiles=[{"profile_id": pid} for pid in profile_ids],
                content_hash=snapshot_hash,
                created_at=_now(),
            )
        )
    release = repository.get_release(release_version)
    if release is None:
        repository.create_release(
            StandardRelease(
                release_id=f"REL-{release_version}",
                version=release_version,
                title=f"AES {release_version}",
                description="S8 test standard",
                status=ReleaseStatus.RELEASED,
                rule_ids=rule_ids,
                profile_ids=profile_ids,
                snapshot_id=snapshot_id,
                content_hash=snapshot_hash,
                created_at=_now(),
            )
        )
    return {"release": release_version, "snapshot": snapshot_id, "hash": snapshot_hash}


def _rule_dict(rule) -> dict[str, Any]:
    verification = getattr(rule, "verification", {})
    if hasattr(verification, "to_dict"):
        verification = verification.to_dict()
    elif hasattr(verification, "__dict__"):
        verification = vars(verification)
    return {
        "rule_id": rule.rule_id,
        "rule_version": rule.rule_version,
        "title": rule.title,
        "description": rule.description,
        "level": rule.level.value if hasattr(rule.level, "value") else str(rule.level),
        "status": rule.status.value if hasattr(rule.status, "value") else str(rule.status),
        "category": rule.category,
        "domain": rule.domain,
        "scope": rule.scope,
        "applies_to": rule.applies_to,
        "requirement": rule.requirement,
        "rationale": rule.rationale,
        "risk": rule.risk,
        "remediation": rule.remediation,
        "verification": verification or {},
        "evidence_level": rule.evidence_level.value
        if hasattr(rule.evidence_level, "value")
        else str(rule.evidence_level),
        "parameters": rule.parameters or {},
    }


def _hash(value: str) -> str:
    import hashlib

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_audit_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
    release_version: str = "1.0.0",
) -> dict[str, Any]:
    """Full S8 harness: standards (8 rules in release) + inspector + validator."""
    sh = build_standards_harness(tmp_path / "std", home=home)
    handle: StorageHandle = sh["handle"]
    sh["standards_service"].seed_from_directory(Path("standards"))
    standard = create_test_standard(
        sh["standards_repository"], release_version=release_version
    )
    inspector_repository = InspectorRepository(handle)
    validator_repository = ValidatorRepository(handle)
    inspector = InspectorService(inspector_repository)
    audit_service = AuditService(
        standards_repository=sh["standards_repository"],
        validator_repository=validator_repository,
        inspector_repository=inspector_repository,
    )
    return {
        **sh,
        "inspector_repository": inspector_repository,
        "validator_repository": validator_repository,
        "inspector": inspector,
        "audit_service": audit_service,
        "standard": standard,
        "release_version": release_version,
    }


def write_project(
    root: Path,
    files: dict[str, str],
) -> Path:
    """Materialize a fixture project from relative-path -> content mapping."""
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


def compliant_python_agent() -> dict[str, str]:
    """Compliant fixture: loop termination, timeouts, approvals, sources."""
    return {
        "README.md": "# Compliant Agent\n\n验收命令: uv run pytest\n",
        "pyproject.toml": (
            "[project]\n"
            "name = 'compliant-agent'\n"
            "version = '0.1.0'\n"
            "dependencies = ['requests', 'openai', 'pydantic']\n"
            "[tool.pytest.ini_options]\n"
            "testpaths = ['tests']\n"
        ),
        "agent.py": (
            "import requests\n"
            "from pydantic import BaseModel\n"
            "def run():\n"
            "    max_steps = 10\n"
            "    step = 0\n"
            "    while step < max_steps:\n"
            "        resp = requests.get('https://example.com', timeout=30)\n"
            "        step += 1\n"
            "        if resp.status_code == 200:\n"
            "            break\n"
            "def delete_data(path, approved):\n"
            "    if not approved:\n"
            "        return\n"
            "    import os\n"
            "    os.remove(path)\n"
        ),
        "knowledge/entries.yaml": (
            "- id: k1\n  statement: 工具调用需要超时\n  source: book/chapter2.md\n"
        ),
        "backups/config.yaml.bak": "previous config\n",
        "tests/test_agent.py": (
            "def test_run():\n    assert True\n"
        ),
        "experiments/results/e1.json": (
            '{"status": "PASSED", "gates": [{"gate_id": "g1", "passed": true}], '
            '"artifacts": ["metrics.json"]}\n'
        ),
        ".aes/project.yaml": "project_id: compliant-project\nprofiles: [base-agent, tool-agent]\n",
        ".aes/aes.lock": (
            "standard:\n  release: 1.0.0\n  snapshot: SNAP-TEST\n"
            "profiles:\n  base-agent: 1.0.0\n  tool-agent: 1.0.0\n"
        ),
    }


def violating_python_agent() -> dict[str, str]:
    """Violating fixture: infinite loop, no timeout, write w/o approval, secret."""
    return {
        "README.md": "# Violating Agent\n",
        "pyproject.toml": (
            "[project]\nname = 'violating-agent'\nversion = '0.1.0'\n"
            "dependencies = ['requests']\n"
        ),
        "agent.py": (
            "import requests, os\n"
            "def run():\n"
            "    while True:\n"
            "        resp = requests.get('https://example.com')\n"
            "        os.remove('/tmp/data')\n"
            "        subprocess.run(['rm', '-rf', '/tmp/x'], shell=True)\n"
        ),
        ".env": "OPENAI_API_KEY=sk-abcdefghijklmnopqrstuvwx\n",
        "knowledge/entries.yaml": "- id: k1\n  statement: 未经引用的知识内容\n",
    }


def rag_agent_project() -> dict[str, str]:
    return {
        "README.md": "# RAG Agent\n",
        "pyproject.toml": (
            "[project]\nname = 'rag-agent'\nversion = '0.1.0'\n"
            "dependencies = ['langchain', 'openai', 'chromadb']\n"
        ),
        "rag.py": (
            "from langchain.vectorstores import Chroma\n"
            "def search(query):\n"
            "    docs = vectorstore.similarity_search(query, top_k=5)\n"
            "    return [{'text': d.page_content, 'source': d.metadata['source']} for d in docs]\n"
        ),
    }

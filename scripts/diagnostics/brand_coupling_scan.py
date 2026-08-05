"""S13 E3: scan the generic core for brand coupling.

Brand words (claude/mimo/deepseek/codex/cursor) are allowed ONLY in
adapters, provider profiles, tests and docs. The generic core (contracts,
registries, orchestration, policy, events, repository, generic DB columns)
must be free of them. This scan must be human-confirmed (tests/fixtures can
legitimately contain brand names).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CORE_FILES = [
    "packages/aes-api/src/aes_api/e3/contracts.py",
    "packages/aes-api/src/aes_api/e3/registries.py",
    "packages/aes-api/src/aes_api/e3/orchestration.py",
    "packages/aes-api/src/aes_api/e3/policy.py",
    "packages/aes-api/src/aes_api/e3/events.py",
    "packages/aes-api/src/aes_api/e3/repository.py",
    "packages/aes-api/src/aes_api/e3/__init__.py",
    "packages/aes-api/src/aes_api/storage/e3_models.py",
    "packages/aes-storage/src/aes_storage/migrations/versions/0015_e3.py",
    # Generic API schema (the /e3 router surface). services.py is the
    # composition root where the ClaudeCodeAgentHost adapter is wired in and is
    # intentionally not scanned.
    "packages/aes-api/src/aes_api/routers.py",
]
BRAND_PATTERN = re.compile(r"(?i)\b(claude|mimo|deepseek|codex|cursor)\b")

# Human-reviewed exceptions in the core (legitimate protocol/file names).
ALLOWED_CORE_PATTERNS = (
    "claude.md",  # generic config file name in DEFAULT_FORBIDDEN_FILES
    ".claude",    # generic config dir name in DEFAULT_FORBIDDEN_FILES
)


def scan() -> list[str]:
    findings: list[str] = []
    for rel in CORE_FILES:
        path = REPO / rel
        if not path.exists():
            findings.append(f"missing: {rel}")
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            lowered = line.lower()
            if any(allow in lowered for allow in ALLOWED_CORE_PATTERNS):
                continue
            if BRAND_PATTERN.search(line):
                findings.append(f"{rel}:{lineno}: {line.strip()}")
    return findings


if __name__ == "__main__":
    findings = scan()
    if findings:
        print(f"[FAIL] brand coupling detected ({len(findings)}):")
        for item in findings:
            print(f"  - {item}")
        print("Brand words are allowed only in adapters, provider profiles, tests, docs.")
        sys.exit(1)
    print("[OK] generic core is brand-free")

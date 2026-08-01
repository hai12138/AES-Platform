"""Verify the main workspace was not modified during an isolated review.

Usage:
    python scripts/review-isolation/verify_isolation.py \
        --repo-root <root> --review-root <sandbox>

Exit code 0: the workspace hash baseline is unchanged (isolation held).
Exit code 1: the workspace changed (isolation failed) with a diff summary.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from create_review_sandbox import workspace_baseline


def verify_isolation(repo_root: Path, review_root: Path) -> list[str]:
    """Return a list of isolation violations (empty means isolation held)."""
    repo_root = repo_root.resolve()
    review_root = review_root.resolve()
    errors: list[str] = []
    if repo_root == review_root:
        return ["review root must differ from the workspace root"]
    baseline_path = review_root / "main_workspace_baseline.json"
    if not baseline_path.exists():
        return ["sandbox baseline main_workspace_baseline.json is missing"]
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))["files"]

    current = workspace_baseline(repo_root)
    removed = sorted(set(baseline) - set(current))
    added = sorted(set(current) - set(baseline))
    modified = sorted(
        path for path in set(baseline) & set(current) if baseline[path] != current[path]
    )
    if removed:
        errors.append(f"workspace files removed during review: {removed}")
    if added:
        errors.append(f"workspace files added during review: {added}")
    if modified:
        errors.append(f"workspace files modified during review: {modified}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--review-root", type=Path, required=True)
    args = parser.parse_args(argv)
    violations = verify_isolation(args.repo_root, args.review_root)
    if violations:
        print(f"[FAIL] review isolation violated: {len(violations)} item(s)")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("[OK] review isolation held: workspace unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())

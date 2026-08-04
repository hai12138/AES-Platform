"""RC3 diagnostics: pytest collection inventory plugin.

Captures the real pytest collection result through hooks (``item.nodeid``)
instead of parsing terminal text. It only writes inventory files and never
imports or modifies AES product runtime logic.

Required environment:
    AES_RC3_INVENTORY_OUTPUT_DIR=<output directory>

Loaded with: pytest -p rc3_pytest_inventory_plugin
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib

import pytest


_state = {
    "out_dir": None,
    "selected": [],
    "deselected": [],
    "collection_errors": 0,
    "pytest_version": pytest.__version__,
}


def _output_dir() -> pathlib.Path:
    raw = os.environ.get("AES_RC3_INVENTORY_OUTPUT_DIR")
    if not raw:
        raise RuntimeError("AES_RC3_INVENTORY_OUTPUT_DIR is not set")
    path = pathlib.Path(raw)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _atomic_write(path: pathlib.Path, content: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pytest_deselected(items) -> None:  # noqa: D401 - pytest hook
    for item in items:
        _state["deselected"].append(item.nodeid)


def pytest_collection_finish(session) -> None:
    _state["out_dir"] = _output_dir()
    _state["selected"] = [item.nodeid for item in session.items]
    _write_inventory()


def _write_inventory() -> None:
    out = _state["out_dir"]
    selected = _state["selected"]
    deselected = _state["deselected"]

    node_ids_text = "\n".join(selected) + ("\n" if selected else "")
    deselected_text = "\n".join(deselected) + ("\n" if deselected else "")

    files: list[str] = []
    seen_files: set[str] = set()
    counts: dict[str, int] = {}
    for node in selected:
        first = node.split("::", 1)[0]
        counts[first] = counts.get(first, 0) + 1
        if first not in seen_files:
            seen_files.add(first)
            files.append(first)

    node_ids_path = out / "all-node-ids.txt"
    _atomic_write(node_ids_path, node_ids_text)
    _atomic_write(out / "deselected-node-ids.txt", deselected_text)
    test_files_text = "\n".join(files) + ("\n" if files else "")
    test_files_path = out / "all-test-files.txt"
    _atomic_write(test_files_path, test_files_text)
    _atomic_write(
        out / "node-counts-by-file.json",
        json.dumps(counts, ensure_ascii=False, indent=2),
    )

    unique = len(set(selected))
    inventory = {
        "schema_version": 1,
        "pytest_version": _state["pytest_version"],
        "selected_node_count": len(selected),
        "deselected_node_count": len(deselected),
        "unique_node_count": unique,
        "duplicate_node_count": len(selected) - unique,
        "test_file_count": len(files),
        "collection_errors": _state["collection_errors"],
        "node_ids_sha256": _sha256(node_ids_path),
        "test_files_sha256": _sha256(test_files_path),
    }
    _atomic_write(out / "inventory.json", json.dumps(inventory, ensure_ascii=False, indent=2))

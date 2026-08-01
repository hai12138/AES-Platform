"""Final architecture invariants: DAG, module skeleton, processing chain."""

from __future__ import annotations

from pathlib import Path

import yaml

REQUIRED_DOCS = [
    "docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md",
    "docs/architecture/PRODUCT-REQUIREMENTS.md",
    "docs/architecture/SYSTEM-ARCHITECTURE.md",
    "docs/architecture/DOMAIN-MODEL.md",
    "docs/architecture/BOOK-KERNEL-DESIGN.md",
    "docs/architecture/EVIDENCE-MODEL.md",
    "docs/architecture/EXPERIMENT-MODEL.md",
    "docs/architecture/STANDARDS-MODEL.md",
    "docs/architecture/SKILLS-ARCHITECTURE.md",
    "docs/architecture/ADAPTER-ARCHITECTURE.md",
    "docs/architecture/STORAGE-MODEL.md",
    "docs/architecture/SECURITY-MODEL.md",
    "docs/architecture/UPDATE-MODEL.md",
    "docs/architecture/COMPATIBILITY-MATRIX.md",
    "docs/architecture/TEST-STRATEGY.md",
    "MILESTONES.md",
    "AGENTS.md",
]

REQUIRED_TOP_LEVEL_DIRS = [
    "docs/adr",
    "schemas",
    "packages",
    "standards",
    "workflows",
    "skills",
    "adapters",
    "knowledge",
    "experiments",
    "templates",
    "installer",
    "registry",
    "tests",
    "reports/stages",
]


def _manifest(repo_root: Path) -> dict:
    return yaml.safe_load((repo_root / "registry/architecture/module-dependencies.yaml").read_text(encoding="utf-8"))


def test_required_docs_exist(repo_root: Path) -> None:
    for rel in REQUIRED_DOCS:
        assert (repo_root / rel).exists(), f"missing required document: {rel}"


def test_required_directories_exist(repo_root: Path) -> None:
    for rel in REQUIRED_TOP_LEVEL_DIRS:
        assert (repo_root / rel).is_dir(), f"missing required directory: {rel}"


def test_module_dependency_graph_is_acyclic(repo_root: Path) -> None:
    modules = _manifest(repo_root)["modules"]
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str, stack: list[str]) -> None:
        assert name not in visiting, f"cycle detected: {' -> '.join(stack + [name])}"
        if name in visited:
            return
        visiting.add(name)
        for dep in modules[name]["dependencies"]:
            visit(dep, stack + [name])
        visiting.remove(name)
        visited.add(name)

    for name in modules:
        visit(name, [])


def test_dependencies_stay_in_same_or_earlier_layers(repo_root: Path) -> None:
    manifest = _manifest(repo_root)
    layers = manifest["layers"]
    modules = manifest["modules"]
    layer_index = {layer: i for i, layer in enumerate(layers)}
    for name, spec in modules.items():
        for dep in spec["dependencies"]:
            assert layer_index[spec["layer"]] >= layer_index[modules[dep]["layer"]], (
                f"{name} depends on later-layer module {dep}"
            )


def test_all_modules_have_package_directories(repo_root: Path) -> None:
    modules = _manifest(repo_root)["modules"]
    for name in modules:
        assert (repo_root / "packages" / name).is_dir(), f"missing packages/{name}/"


def test_book_kernel_is_core_architecture(repo_root: Path) -> None:
    modules = _manifest(repo_root)["modules"]
    for module in ("aes-book", "aes-knowledge", "aes-experiments"):
        assert modules[module]["layer"] == "book-kernel", f"{module} must live in book-kernel layer"


def test_processing_chain_is_complete_and_ordered(repo_root: Path) -> None:
    pipeline = yaml.safe_load((repo_root / "registry/architecture/pipelines.yaml").read_text(encoding="utf-8"))
    assert pipeline.get("book_kernel_core") is True
    chain = [stage["module"] for stage in pipeline["stages"]]
    assert chain == [
        "aes-book",
        "aes-knowledge",
        "aes-evidence",
        "aes-standards",
        "aes-workflows",
        "aes-skills",
        "aes-validator",
        "aes-migration",
    ]

"""Final-architecture validation: module DAG, monorepo skeleton, pipelines."""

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


def _load_yaml(root: Path, rel: str) -> dict:
    path = root / rel
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{rel}: expected a mapping")
    return data


def validate_architecture(root: Path) -> list[str]:
    """Return a list of architecture validation errors (empty when the architecture is sound)."""
    errors: list[str] = []

    for rel in REQUIRED_DOCS:
        if not (root / rel).exists():
            errors.append(f"missing required document: {rel}")
    for rel in REQUIRED_TOP_LEVEL_DIRS:
        if not (root / rel).is_dir():
            errors.append(f"missing required directory: {rel}")

    manifest = _load_yaml(root, "registry/architecture/module-dependencies.yaml")
    layers = manifest.get("layers")
    modules = manifest.get("modules")
    if not isinstance(layers, list) or not layers:
        errors.append("module-dependencies.yaml: 'layers' must be a non-empty list")
        return errors
    if not isinstance(modules, dict) or not modules:
        errors.append("module-dependencies.yaml: 'modules' must be a non-empty mapping")
        return errors

    layer_index = {layer: idx for idx, layer in enumerate(layers)}
    for name, spec in modules.items():
        if spec.get("layer") not in layer_index:
            errors.append(f"module {name}: unknown layer {spec.get('layer')!r}")
        if not (root / "packages" / name).is_dir():
            errors.append(f"module {name}: missing packages/{name}/ directory")
        deps = spec.get("dependencies", [])
        if not isinstance(deps, list):
            errors.append(f"module {name}: 'dependencies' must be a list")
            continue
        for dep in deps:
            if dep not in modules:
                errors.append(f"module {name}: unknown dependency {dep}")
            elif layer_index.get(spec.get("layer"), 0) < layer_index.get(modules[dep].get("layer"), 0):
                errors.append(f"module {name}: dependency {dep} belongs to a later layer")

    if "aes-book" not in modules:
        errors.append("module-dependencies.yaml: 'aes-book' is missing (Book Kernel must be a core module)")
    if "aes-evidence" not in modules:
        errors.append("module-dependencies.yaml: 'aes-evidence' is missing (Evidence Kernel must be a core module)")

    # Cycle detection via DFS on the dependency graph.
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(name: str) -> None:
        if name in visiting:
            cycle = " -> ".join(stack[stack.index(name) :] + [name])
            errors.append(f"module dependency cycle: {cycle}")
            return
        if name in visited:
            return
        visiting.add(name)
        stack.append(name)
        for dep in modules.get(name, {}).get("dependencies", []):
            if dep in modules:
                visit(dep)
        stack.pop()
        visiting.remove(name)
        visited.add(name)

    for name in modules:
        visit(name)

    # Pipeline validation: Book Kernel first, Project Improvement last, chain complete.
    try:
        pipeline = _load_yaml(root, "registry/architecture/pipelines.yaml")
    except (OSError, yaml.YAMLError, ValueError) as exc:
        errors.append(f"pipelines.yaml: {exc}")
        return errors
    stages = pipeline.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append("pipelines.yaml: 'stages' must be a non-empty list")
    else:
        if stages[0].get("module") != "aes-book":
            errors.append("pipelines.yaml: the processing chain must start with the Book Kernel (aes-book)")
        if stages[-1].get("module") != "aes-migration":
            errors.append("pipelines.yaml: the processing chain must end with Project Improvement (aes-migration)")
        seen: list[str] = []
        for stage in stages:
            module = stage.get("module")
            if module in modules and module not in seen:
                seen.append(module)
            elif module not in modules:
                errors.append(f"pipelines.yaml: unknown pipeline module {module!r}")
        expected_chain = ["aes-book", "aes-knowledge", "aes-evidence", "aes-standards",
                          "aes-workflows", "aes-skills", "aes-validator", "aes-migration"]
    if seen != expected_chain:
        errors.append(f"pipelines.yaml: chain mismatch, got {seen}, expected {expected_chain}")

    evidence_edges_path = root / "registry" / "architecture" / "evidence-edges.yaml"
    if evidence_edges_path.exists():
        try:
            evidence = _load_yaml(root, "registry/architecture/evidence-edges.yaml")
        except (OSError, yaml.YAMLError, ValueError) as exc:
            errors.append(f"evidence-edges.yaml: {exc}")
            return errors
        edges = evidence.get("edges")
        if not isinstance(edges, list) or not edges:
            errors.append("evidence-edges.yaml: 'edges' must be a non-empty list")
        else:
            known_nodes = {
                "SourceSnapshot", "SourceFile", "SourceBlock", "KnowledgeAtom",
                "Experiment", "ExperimentRun", "EvidenceArtifact", "RuleCandidate",
                "StandardRule", "Profile", "ValidatorCheck", "Workflow", "Skill",
                "ProjectFinding", "MigrationAction", "CompileRun", "AtomizationRun",
                "ReviewDecision", "ExperimentDeclaration", "ExternalReference",
                # ADR-0004 (S5)
                "ExperimentVersion", "ExperimentResult", "Environment", "ExperimentGate",
                # ADR-0005 (S6)
                "StandardRuleVersion", "StandardRelease", "StandardSnapshot",
                "Exception", "GovernanceReview",
            }
            known_edges = {
                "CONTAINS", "DERIVED_FROM", "SUPPORTS", "CONTRADICTS", "VERIFIES",
                "PARTIALLY_VERIFIES", "INVALIDATES", "IMPLEMENTS", "USED_BY",
                "APPLIES_TO", "VIOLATES", "REMEDIATED_BY", "SUPERSEDES",
                "COMPILED_FROM", "REFINES", "DUPLICATES", "RELATED_TO",
                "DECLARES_EXPERIMENT", "REFERENCES_EXTERNAL", "REVIEWED_AS",
                # ADR-0004 (S5)
                "DECLARED_BY", "REGISTERED_FROM", "VERSION_OF", "EXECUTED_AS",
                "PRODUCED", "MEASURED_BY", "EVALUATED_BY", "PASSED_GATE",
                "FAILED_GATE", "RUN_IN",
                # ADR-0005 (S6)
                "PROPOSES", "PROMOTED_TO", "INCLUDED_IN", "REQUIRES",
                "CONFLICTS_WITH", "EXEMPTED_BY", "RELEASED_IN",
            }
            for combo in edges:
                if combo.get("from") not in known_nodes:
                    errors.append(f"evidence-edges.yaml: unknown from node {combo.get('from')!r}")
                if combo.get("edge") not in known_edges:
                    errors.append(f"evidence-edges.yaml: unknown edge {combo.get('edge')!r}")
                if combo.get("to") not in known_nodes:
                    errors.append(f"evidence-edges.yaml: unknown to node {combo.get('to')!r}")
    return errors

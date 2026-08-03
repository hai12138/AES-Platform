"""AES Lab CLI: `aes book` commands (S3)."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import typer

from aes_book.compiler import BookCompiler, CompileStatus
from aes_book.mirror import MirrorManager
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.config.model import default_aes_home
from aes_core.config.runtime import RuntimeConfig
from aes_core.errors import AesError
from aes_knowledge.atomizer import KnowledgeAtomizer
from aes_knowledge.evidence import EvidenceGraph, TraceService
from aes_knowledge.retrieval.context import ContextAssembler
from aes_knowledge.retrieval.embedding import DeterministicEmbeddingProvider
from aes_knowledge.retrieval.evaluation.runner import EvaluationRunner
from aes_knowledge.retrieval.fts5 import FtsIndexManager
from aes_knowledge.retrieval.index import IndexManager
from aes_knowledge.retrieval.projection import KnowledgeAtomProjector, SourceBlockProjector
from aes_knowledge.retrieval.retrieval import RetrievalService, SearchOptions
from aes_knowledge.retrieval.model.types import SearchResult
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.vector import create_vector_store
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_experiments.evidence import ExperimentEvidence
from aes_experiments.service import ExperimentService
from aes_experiments.storage.repository import ExperimentRepository
from aes_standards.evidence import StandardsEvidence
from aes_standards.service import StandardsService
from aes_standards.storage.repository import StandardsRepository
from aes_storage.engine import StorageHandle, create_engine, is_initialized, open_storage
from aes_storage.migrate import upgrade_to_head
from aes_inspector.service import InspectorService
from aes_inspector.storage.repository import InspectorRepository
from aes_validator.audit import AuditService
from aes_validator.reports import (
    render_html,
    render_json,
    render_markdown,
    render_sarif,
    render_terminal,
)
from aes_validator.storage.repository import ValidatorRepository
from aes_evaluation.dataset import load_dataset
from aes_evaluation.reports import (
    render_assurance,
    render_evaluation_html,
    render_evaluation_json,
    render_evaluation_markdown,
    render_evaluation_terminal,
)
from aes_evaluation.runtime.adapters import (
    CommandRuntimeAdapter,
    FixtureRuntimeAdapter,
    HttpRuntimeAdapter,
    RuntimeAdapterRegistry,
)
from aes_evaluation.runtime.sandbox import SandboxPolicy
from aes_evaluation.service import EvaluationService
from aes_evaluation.storage.repository import EvaluationRepository
from aes_evaluation.model.enums import ExecutionMode
from aes_workflows.service import WorkflowService
from aes_workflows.storage.repository import WorkflowRepository
from aes_skills.service import SkillService
from aes_skills.storage.repository import SkillRepository
from aes_adapters.service import IntegrationService
from aes_adapters.storage.repository import HostAdapterRepository
from aes_cli.host_commands import adapters_app, mcp_app, tools_app
from aes_cli.project_commands import (
    experience_app,
    migrate_app,
    project_app,
    worktree_app,
)
from aes_cli.product_commands import (
    backup_app,
    install_app,
    release_app,
    setup_app,
    system_app,
    ui_app,
    uninstall_app,
    update_app,
)
from aes_cli.retrieval_projectors import (
    ExperimentProjector,
    ExperimentResultProjector,
    ProfileProjector,
    RuleCandidateProjector,
    StandardReleaseProjector,
    StandardRuleProjector,
)

app = typer.Typer(name="aes", help="AES Lab - Agent Engineering Standard Laboratory")
book_app = typer.Typer(help="Book Compiler: deterministic snapshot -> Source Block pipeline")
app.add_typer(book_app, name="book")
knowledge_app = typer.Typer(help="Knowledge Atomizer and Evidence Graph")
app.add_typer(knowledge_app, name="knowledge")
evidence_app = typer.Typer(help="Evidence Graph queries")
app.add_typer(evidence_app, name="evidence")
experiment_app = typer.Typer(help="Experiment Registry and Harness")
app.add_typer(experiment_app, name="experiment")
standard_app = typer.Typer(help="Standards Compiler and Governance")
app.add_typer(standard_app, name="standard")
profile_app = typer.Typer(help="Profile composition")
app.add_typer(profile_app, name="profile")
exception_app = typer.Typer(help="Rule exceptions")
app.add_typer(exception_app, name="exception")
retrieval_app = typer.Typer(help="Retrieval evaluation")
app.add_typer(retrieval_app, name="retrieval")
retrieval_dataset_app = typer.Typer(help="Retrieval evaluation datasets")
retrieval_app.add_typer(retrieval_dataset_app, name="dataset")
# `aes project` group: S8 inspector commands (below) and S12 creation/baseline
# commands share the project_app imported from aes_cli.project_commands.
evaluate_app = typer.Typer(help="Runtime Evaluation (S9)")
app.add_typer(evaluate_app, name="evaluate")
evaluate_dataset_app = typer.Typer(help="Evaluation datasets")
evaluate_app.add_typer(evaluate_dataset_app, name="dataset")
semantic_review_app = typer.Typer(help="Semantic Review (S9)")
app.add_typer(semantic_review_app, name="semantic-review")
workflow_app = typer.Typer(help="Workflow engine (S10)")
app.add_typer(workflow_app, name="workflow")
skills_app = typer.Typer(help="Canonical Skill Compiler (S10)")
app.add_typer(skills_app, name="skills")
app.add_typer(mcp_app, name="mcp")
app.add_typer(tools_app, name="tools")
app.add_typer(adapters_app, name="adapters")
app.add_typer(project_app, name="project")
app.add_typer(migrate_app, name="migrate")
app.add_typer(worktree_app, name="worktree")
app.add_typer(experience_app, name="experience")
app.add_typer(setup_app, name="setup")
app.add_typer(ui_app, name="ui")
app.add_typer(system_app, name="system")
app.add_typer(backup_app, name="backup")
app.add_typer(update_app, name="update")
app.add_typer(release_app, name="release")
app.add_typer(install_app, name="install")
app.add_typer(uninstall_app, name="uninstall")


def _runtime() -> RuntimeConfig:
    return RuntimeConfig.from_defaults()


def _sources_root(config: RuntimeConfig) -> Path:
    configured = config.get("sources.root")
    if configured:
        return Path(str(configured)).expanduser().resolve()
    home = Path(str(config.get("aes_home") or default_aes_home()))
    return (home / "sources").resolve()


def _open_storage(config: RuntimeConfig) -> StorageHandle:
    url = str(config.get("storage_url"))
    if not is_initialized(create_engine(url)):
        upgrade_to_head(url)
    return open_storage(url)


def _components():
    config = _runtime()
    handle = _open_storage(config)
    repository = SourceRepository(handle)
    compiler_repository = CompilerRepository(handle)
    sources_root = _sources_root(config)
    mirror_manager = MirrorManager(sources_root, repository)
    compiler = BookCompiler(
        sources_root,
        repository,
        compiler_repository,
        verifier=mirror_manager.verify_snapshot,
    )
    return config, handle, repository, compiler


def _knowledge_components():
    config = _runtime()
    handle = _open_storage(config)
    repository = SourceRepository(handle)
    compiler_repository = CompilerRepository(handle)
    knowledge_repository = KnowledgeRepository(handle)
    atomizer = KnowledgeAtomizer(
        compiler_repository,
        knowledge_repository,
        repository,
    )
    trace = TraceService(knowledge_repository, compiler_repository)
    graph = EvidenceGraph(knowledge_repository)
    return handle, atomizer, trace, graph, knowledge_repository, compiler_repository


def _experiment_components():
    config = _runtime()
    handle = _open_storage(config)
    source_repository = SourceRepository(handle)
    compiler_repository = CompilerRepository(handle)
    experiment_repository = ExperimentRepository(handle)
    evidence = ExperimentEvidence(handle)
    configured = config.get("experiments.root")
    if configured:
        experiments_root = Path(str(configured)).expanduser().resolve()
    else:
        home = Path(str(config.get("aes_home") or default_aes_home()))
        experiments_root = (home / "experiments" / "workspaces").resolve()
    service = ExperimentService(
        repository=experiment_repository,
        compiler_repository=compiler_repository,
        source_repository=source_repository,
        evidence=evidence,
        experiments_root=experiments_root,
        sources_root=_sources_root(config),
    )
    return handle, service


def _standards_components():
    config = _runtime()
    handle = _open_storage(config)
    standards_repository = StandardsRepository(handle)
    evidence = StandardsEvidence(handle)
    service = StandardsService(
        repository=standards_repository,
        evidence=evidence,
    )
    return handle, service


def _block_dict(block) -> dict | None:
    if block is None:
        return None
    return {
        "file_path": block.file_path,
        "start_line": block.start_line,
        "end_line": block.end_line,
        "raw_content": block.raw_content,
        "content_hash": block.content_hash,
    }


def _retrieval_components():
    config = _runtime()
    handle = _open_storage(config)
    source_repository = SourceRepository(handle)
    compiler_repository = CompilerRepository(handle)
    knowledge_repository = KnowledgeRepository(handle)
    retrieval_repository = RetrievalRepository(handle)
    fts = FtsIndexManager(handle)
    home = Path(str(config.get("aes_home") or default_aes_home()))
    vector_root = home / "indexes" / "lancedb"
    vector_store = create_vector_store(backend="lancedb", root=vector_root)
    embedding = DeterministicEmbeddingProvider()
    block_lookup = lambda block_id: _block_dict(compiler_repository.get_block(block_id))
    retrieval = RetrievalService(
        retrieval_repository,
        fts,
        vector_store=vector_store,
        embedding_provider=embedding,
        block_lookup=block_lookup,
    )
    index_manager = IndexManager(
        retrieval_repository,
        fts,
        vector_store,
        embedding,
        vector_store_root=str(vector_root),
    )
    projectors = [
        SourceBlockProjector(compiler_repository, source_repository=source_repository),
        KnowledgeAtomProjector(knowledge_repository),
        ExperimentProjector(handle),
        ExperimentResultProjector(handle),
        RuleCandidateProjector(handle),
        StandardRuleProjector(handle),
        ProfileProjector(handle),
        StandardReleaseProjector(handle),
    ]
    return (
        handle,
        index_manager,
        retrieval,
        retrieval_repository,
        projectors,
    )


def _project_components():
    config = _runtime()
    handle = _open_storage(config)
    inspector_repository = InspectorRepository(handle)
    service = InspectorService(inspector_repository)
    return handle, service, inspector_repository


def _audit_components():
    handle = _open_storage(config := _runtime())
    standards_repository = StandardsRepository(handle)
    validator_repository = ValidatorRepository(handle)
    inspector_repository = InspectorRepository(handle)
    service = AuditService(
        standards_repository=standards_repository,
        validator_repository=validator_repository,
        inspector_repository=inspector_repository,
    )
    return handle, service, validator_repository, standards_repository


def _evaluation_components():
    handle = _open_storage(config := _runtime())
    repository = EvaluationRepository(handle)
    adapters = RuntimeAdapterRegistry()
    adapters.register(FixtureRuntimeAdapter())
    adapters.register(
        CommandRuntimeAdapter(
            lambda: [__import__("sys").executable, "agent.py"]
        )
    )
    adapters.register(HttpRuntimeAdapter())
    service = EvaluationService(repository, adapter_registry=adapters)
    return handle, service, repository


def _workflow_components():
    handle = _open_storage(config := _runtime())
    repository = WorkflowRepository(handle)
    service = WorkflowService(repository)
    return handle, service, repository


def _skill_components():
    handle = _open_storage(config := _runtime())
    workflow_service = WorkflowService(WorkflowRepository(handle))
    repository = SkillRepository(handle)
    home = Path(str(config.get("aes_home") or default_aes_home()))
    from aes_core.resources import skills_root

    source_root = skills_root()
    output_root = home / "skills-artifacts"
    service = SkillService(
        repository,
        workflow_service,
        output_root=output_root,
        source_root=source_root,
    )
    return handle, service, repository, workflow_service


def _resolve_evaluation_dataset(repository, value: str):
    from pathlib import Path as _Path

    path = _Path(value)
    if path.exists():
        return load_dataset(path)
    dataset = repository.get_dataset(value)
    if dataset is None:
        typer.echo(f"unknown dataset {value}", err=True)
        raise typer.Exit(3)
    return dataset


def _search_terminal(data: dict) -> str:
    lines = [
        f"run: {data.get('run_id', '')}",
        f"snapshot: {data.get('index_snapshot_id', '')}",
        f"latency: {data.get('latency_ms', 0)} ms",
        f"mode: {data.get('mode', '')}",
    ]
    for result in data.get("results", []):
        lines.append(
            f"#{result['rank']} [{result['group']}] L{result['authority_level'][1:]} "
            f"{result['document_type']} {result['title']} "
            f"(score={result['relevance_score']}, source={result['source']})"
        )
        citation = result.get("citation") or {}
        if citation:
            lines.append(
                f"    citation={citation.get('citation_id', '')} "
                f"valid={citation.get('valid', False)} "
                f"reason={citation.get('validation_reason', '')}"
            )
    return "\n".join(lines)


def _resolve_snapshot(repository: SourceRepository, value: str):
    snapshot = repository.get_snapshot(value)
    if snapshot is not None:
        return snapshot
    for definition in repository.list_definitions():
        snapshot = repository.get_snapshot_by_commit(definition.source_id, value)
        if snapshot is not None:
            return snapshot
    return None


@contextmanager
def _errors() -> Any:
    try:
        yield
    except AesError as exc:
        typer.echo(f"error: {exc.message}", err=True)
        raise typer.Exit(1)


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        typer.echo(_terminal(data))


def _terminal(data: Any) -> str:
    if isinstance(data, dict) and "snapshot_id" in data and "status" in data:
        lines = [
            f"snapshot: {data['snapshot_id']}",
            f"status: {data['status']}",
            f"documents: {data.get('document_count', '?')}",
            f"changed: {data.get('changed_count', 0)}",
            f"reused: {data.get('reused_count', 0)}",
            f"dense_index: {data.get('dense_index', False)}",
            f"elapsed_ms: {data.get('elapsed_ms', 0)}",
        ]
        for doc_type, count in sorted(data.get("document_type_counts", {}).items()):
            lines.append(f"  {doc_type}: {count}")
        return "\n".join(lines)
    if isinstance(data, dict) and "status" in data and "usable" in data:
        lines = [
            f"status: {data['status']}",
            f"usable: {data['usable']}",
            f"blocks: {data['block_count']}",
            f"files: {data['file_count']} (succeeded {data['succeeded_file_count']}, failed {data['failed_file_count']})",
            f"output_hash: {data['output_hash']}",
        ]
        for block_type, count in sorted(data.get("block_counts", {}).items()):
            lines.append(f"  {block_type}: {count}")
        return "\n".join(lines)
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


@book_app.command("compile")
def book_compile(
    snapshot: str = typer.Argument(..., help="snapshot_id or commit SHA"),
    incremental: bool = typer.Option(True, "--incremental/--full-rebuild", help="incremental by default"),
    full_rebuild: bool = typer.Option(False, "--full-rebuild", help="force full rebuild"),
    as_json: bool = typer.Option(False, "--json", help="JSON output"),
) -> None:
    """Compile a source snapshot into Source Blocks."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        snapshot_model = _resolve_snapshot(repository, snapshot)
        if snapshot_model is None:
            typer.echo(f"unknown snapshot {snapshot}", err=True)
            raise typer.Exit(2)
        result = compiler.compile(snapshot_model, incremental=incremental, full_rebuild=full_rebuild)
        _emit(result.to_dict(), as_json)


@book_app.command("inspect")
def book_inspect(
    snapshot: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Inspect the latest compile for a snapshot."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        result = compiler.inspect(snapshot)
        if result is None:
            typer.echo("no compile run for snapshot", err=True)
            raise typer.Exit(3)
        data = result.to_dict()
        data["documents"] = [
            {
                "file": doc.file_path,
                "class": doc.file_class.value,
                "status": doc.status.value,
                "blocks": doc.block_count,
                "lines": doc.line_count,
            }
            for doc in result.documents
        ]
        _emit(data, as_json)


@book_app.command("inspect-block")
def book_inspect_block(
    block_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Inspect a single Source Block."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        block = compiler.inspect_block(block_id)
        if block is None:
            typer.echo(f"unknown block {block_id}", err=True)
            raise typer.Exit(4)
        data = {
            "snapshot_block_id": block.snapshot_block_id,
            "logical_block_id": block.logical_block_id,
            "snapshot_id": block.snapshot_id,
            "file_path": block.file_path,
            "block_type": block.block_type.value,
            "ordinal": block.ordinal,
            "heading_path": block.heading_path,
            "start_line": block.start_line,
            "end_line": block.end_line,
            "content_hash": block.content_hash,
            "raw_content": block.raw_content,
            "meta": block.meta,
        }
        _emit(data, as_json)


@book_app.command("validate")
def book_validate(
    snapshot: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Compile (idempotent) and report diagnostics."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        snapshot_model = _resolve_snapshot(repository, snapshot)
        if snapshot_model is None:
            typer.echo(f"unknown snapshot {snapshot}", err=True)
            raise typer.Exit(2)
        result = compiler.validate(snapshot_model.snapshot_id)
        data = result.to_dict()
        data["diagnostics"] = [
            {
                "level": d.level.value,
                "code": d.code,
                "message": d.message,
                "document_id": d.document_id,
                "line_no": d.line_no,
            }
            for d in result.diagnostics
        ]
        _emit(data, as_json)


@book_app.command("diff")
def book_diff(
    old: str = typer.Argument(...),
    new: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Diff two compiles (run ids or snapshot ids)."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        data = compiler.diff(old, new)
        _emit(data, as_json)


@book_app.command("status")
def book_status(
    snapshot: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Show compile status for a snapshot."""
    with _errors():
        _config, _handle, repository, compiler = _components()
        status = compiler.status(snapshot)
        value = status.value if status else None
        _emit({"snapshot": snapshot, "status": value}, as_json)


# ---------------------------------------------------------------- knowledge
@knowledge_app.command("build")
def knowledge_build(
    compile_run: str = typer.Argument(...),
    incremental: bool = typer.Option(True, "--incremental/--full-rebuild"),
    full_rebuild: bool = typer.Option(False, "--full-rebuild"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Atomize a compile run into Knowledge Atoms."""
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        result = atomizer.atomize(compile_run, incremental=incremental, full_rebuild=full_rebuild)
        _emit(result.to_dict(), as_json)


@knowledge_app.command("status")
def knowledge_status(
    compile_run: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        status = atomizer.status(compile_run)
        _emit({"compile_run": compile_run, "status": status.value if status else None}, as_json)


@knowledge_app.command("inspect")
def knowledge_inspect(
    knowledge_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        atom = atomizer.inspect(knowledge_id)
        if atom is None:
            typer.echo(f"unknown knowledge atom {knowledge_id}", err=True)
            raise typer.Exit(4)
        _emit(
            {
                "knowledge_id": atom.knowledge_id,
                "type": atom.atom_type.value,
                "title": atom.title,
                "statement": atom.statement,
                "review_status": atom.review_status.value,
                "confidence": atom.confidence,
                "generation_method": atom.generation_method.value,
                "source_blocks": [s.source_block_id for s in atom.source_blocks],
            },
            as_json,
        )


@knowledge_app.command("list")
def knowledge_list(
    status: str = typer.Option(None, "--status"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        atoms = atomizer.list(status=status)
        data = [
            {
                "knowledge_id": atom.knowledge_id,
                "type": atom.atom_type.value,
                "title": atom.title,
                "review_status": atom.review_status.value,
            }
            for atom in atoms
        ]
        _emit(data, as_json)


@knowledge_app.command("review")
def knowledge_review(
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        queue = atomizer.review_queue()
        _emit(queue, as_json)


@knowledge_app.command("accept")
def knowledge_accept(
    knowledge_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason", help="required review reason"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        plan = {"action": "ACCEPT", "knowledge_id": knowledge_id, "reason": reason}
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        atom = atomizer.accept(knowledge_id, reason)
        _emit({"plan": plan, "applied": True, "status": atom.review_status.value}, as_json)


@knowledge_app.command("reject")
def knowledge_reject(
    knowledge_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason", help="required review reason"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, atomizer, _trace, _graph, _kr, _cr = _knowledge_components()
        plan = {"action": "REJECT", "knowledge_id": knowledge_id, "reason": reason}
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        atom = atomizer.reject(knowledge_id, reason)
        _emit({"plan": plan, "applied": True, "status": atom.review_status.value}, as_json)


@knowledge_app.command("trace")
def knowledge_trace(
    knowledge_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _atomizer, trace, _graph, _kr, _cr = _knowledge_components()
        _emit(trace.trace(knowledge_id), as_json)


# ---------------------------------------------------------------- evidence
@evidence_app.command("node")
def evidence_node(
    node_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _atomizer, _trace, graph, _kr, _cr = _knowledge_components()
        node = graph.repository.get_node(node_id)
        if node is None:
            typer.echo(f"unknown node {node_id}", err=True)
            raise typer.Exit(4)
        _emit(
            {
                "node_id": node.node_id,
                "node_type": node.node_type.value,
                "ref_id": node.ref_id,
                "label": node.label,
            },
            as_json,
        )


@evidence_app.command("neighbors")
def evidence_neighbors(
    node_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _atomizer, _trace, graph, _kr, _cr = _knowledge_components()
        _emit(graph.repository.neighbors(node_id), as_json)


@evidence_app.command("path")
def evidence_path(
    from_id: str = typer.Argument(...),
    to_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _atomizer, trace, graph, _kr, _cr = _knowledge_components()
        path = _shortest_path(graph, from_id, to_id)
        _emit({"from": from_id, "to": to_id, "path": path}, as_json)


@evidence_app.command("validate")
def evidence_validate(
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _atomizer, _trace, graph, _kr, _cr = _knowledge_components()
        issues = graph.validate()
        _emit({"valid": not issues, "issues": issues}, as_json)


def _shortest_path(graph: EvidenceGraph, start: str, target: str) -> list[str]:
    from collections import deque

    adjacency: dict[str, list[str]] = {}
    for edge in graph.repository.edges():
        adjacency.setdefault(edge["from_node_id"], []).append(edge["to_node_id"])
        adjacency.setdefault(edge["to_node_id"], []).append(edge["from_node_id"])
    queue: deque[list[str]] = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        current = path[-1]
        if current == target:
            return path
        for neighbor in adjacency.get(current, []):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(path + [neighbor])
    return []


# ---------------------------------------------------------------- experiment
@experiment_app.command("discover")
def experiment_discover(
    compile_run: str = typer.Argument(...),
    incremental: bool = typer.Option(True, "--incremental/--no-incremental"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Discover experiment candidates from a compile run."""
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.discover(compile_run, incremental=incremental), as_json)


@experiment_app.command("candidates")
def experiment_candidates(
    status: str = typer.Option(None, "--status"),
    compile_run: str = typer.Option(None, "--compile-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.candidates(status=status, compile_run_id=compile_run), as_json)


@experiment_app.command("inspect")
def experiment_inspect(
    experiment_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.inspect(experiment_id), as_json)


@experiment_app.command("review")
def experiment_review(
    candidate_id: str = typer.Argument(None, help="optional candidate id"),
    register: bool = typer.Option(False, "--register", help="register the candidate"),
    reject: bool = typer.Option(False, "--reject", help="reject the candidate"),
    reason: str = typer.Option(None, "--reason", help="review reason"),
    experiment_type: str = typer.Option(None, "--experiment-type"),
    run_step: list[str] = typer.Option(None, "--run-step", help="argv step (repeatable)"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Show the review queue or act on one candidate."""
    with _errors():
        _handle, service = _experiment_components()
        if candidate_id is None:
            _emit(service.review_queue(), as_json)
            return
        plan = {
            "candidate_id": candidate_id,
            "action": "REGISTER" if register else "REJECT" if reject else "INSPECT",
            "reason": reason,
        }
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        if register:
            if not reason:
                typer.echo("--reason is required for --register", err=True)
                raise typer.Exit(2)
            steps = [step.split() for step in (run_step or [])]
            _emit(
                service.register(
                    candidate_id,
                    reason=reason,
                    experiment_type=experiment_type,
                    run_steps=steps or None,
                ),
                as_json,
            )
        elif reject:
            if not reason:
                typer.echo("--reason is required for --reject", err=True)
                raise typer.Exit(2)
            _emit(service.reject(candidate_id, reason=reason), as_json)
        else:
            candidate = next(
                (item for item in service.candidates() if item["candidate_id"] == candidate_id),
                None,
            )
            _emit(candidate or {"candidate_id": candidate_id, "detail": "not found"}, as_json)


@experiment_app.command("register")
def experiment_register(
    candidate_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    experiment_type: str = typer.Option("READING_ONLY", "--experiment-type"),
    run_step: list[str] = typer.Option(None, "--run-step", help="argv step (repeatable)"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        plan = {"action": "REGISTER", "candidate_id": candidate_id, "reason": reason}
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        steps = [step.split() for step in (run_step or [])]
        _emit(
            service.register(
                candidate_id,
                reason=reason,
                experiment_type=experiment_type,
                run_steps=steps or None,
            ),
            as_json,
        )


@experiment_app.command("reject")
def experiment_reject(
    candidate_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        plan = {"action": "REJECT", "candidate_id": candidate_id, "reason": reason}
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        _emit(service.reject(candidate_id, reason=reason), as_json)


@experiment_app.command("prepare")
def experiment_prepare(
    experiment_id: str = typer.Argument(...),
    dependency_ok: bool = typer.Option(True, "--dependency-ok/--no-dependency-ok"),
    credential_ok: bool = typer.Option(True, "--credential-ok/--no-credential-ok"),
    hardware_ok: bool = typer.Option(True, "--hardware-ok/--no-hardware-ok"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(
            service.prepare(
                experiment_id,
                dependency_ok=dependency_ok,
                credential_ok=credential_ok,
                hardware_ok=hardware_ok,
            ),
            as_json,
        )


@experiment_app.command("approve")
def experiment_approve(
    experiment_id: str = typer.Argument(...),
    operation: str = typer.Option(..., "--operation"),
    scope: str = typer.Option("", "--scope"),
    reason: str = typer.Option(..., "--reason"),
    expires_hours: float = typer.Option(24.0, "--expires-hours"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Request an approval; run again with --approve-id to approve it."""
    with _errors():
        _handle, service = _experiment_components()
        plan = {
            "action": "REQUEST_APPROVAL",
            "experiment_id": experiment_id,
            "operation": operation,
            "scope": scope,
            "expires_hours": expires_hours,
        }
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        _emit(
            service.request_approval(
                experiment_id,
                operation,
                scope=scope,
                reason=reason,
                expires_in_hours=expires_hours,
            ),
            as_json,
        )


@experiment_app.command("approve-decision")
def experiment_approve_decision(
    approval_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    deny: bool = typer.Option(False, "--deny"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        if deny:
            _emit(service.deny(approval_id, reason=reason), as_json)
        else:
            _emit(service.approve(approval_id, reason=reason), as_json)


@experiment_app.command("run")
def experiment_run(
    experiment_id: str = typer.Argument(...),
    manifest_version: int = typer.Option(None, "--manifest-version"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    keep_workspace: bool = typer.Option(False, "--keep-workspace"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(
            service.run(
                experiment_id,
                manifest_version=manifest_version,
                dry_run=dry_run,
                keep_workspace=keep_workspace,
            ),
            as_json,
        )


@experiment_app.command("cancel")
def experiment_cancel(
    run_id: str = typer.Argument(...),
    reason: str = typer.Option("user cancelled", "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.cancel(run_id, reason=reason), as_json)


@experiment_app.command("status")
def experiment_status(
    experiment_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.status(experiment_id), as_json)


@experiment_app.command("runs")
def experiment_runs(
    experiment_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.runs(experiment_id), as_json)


@experiment_app.command("result")
def experiment_result(
    run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.result(run_id), as_json)


@experiment_app.command("report")
def experiment_report(
    experiment_id: str = typer.Argument(None, help="optional experiment filter"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.report(experiment_id), as_json)


@experiment_app.command("artifacts")
def experiment_artifacts(
    run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.artifacts(run_id), as_json)


@experiment_app.command("reproduce")
def experiment_reproduce(
    run_id: str = typer.Argument(...),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.reproduce(run_id, dry_run=dry_run), as_json)


@experiment_app.command("review-result")
def experiment_review_result(
    result_id: str = typer.Argument(...),
    decision: str = typer.Option("ACCEPT", "--decision"),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        service.review_result(result_id, reason=reason, decision=decision)
        _emit({"result_id": result_id, "decision": decision, "applied": True}, as_json)


@experiment_app.command("validate")
def experiment_validate(
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _experiment_components()
        _emit(service.validate(), as_json)


# ---------------------------------------------------------------- standard
@standard_app.command("compile")
def standard_compile(
    incremental: bool = typer.Option(True, "--incremental/--full-rebuild"),
    full_rebuild: bool = typer.Option(False, "--full-rebuild"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Compile accepted knowledge + reviewed results into candidates."""
    with _errors():
        _handle, service = _standards_components()
        _emit(
            service.compile(incremental=incremental, full_rebuild=full_rebuild),
            as_json,
        )


@standard_app.command("candidates")
def standard_candidates(
    status: str = typer.Option(None, "--status"),
    domain: str = typer.Option(None, "--domain"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.candidates(status=status, domain=domain), as_json)


@standard_app.command("candidate")
def standard_candidate(
    candidate_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.candidate(candidate_id), as_json)


@standard_app.command("review")
def standard_review(
    candidate_id: str = typer.Argument(...),
    decision: str = typer.Option(..., "--decision"),
    reason: str = typer.Option(..., "--reason"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Review a candidate (ACCEPT/REJECT/SUPERSEDE/REVIEW_REQUIRED)."""
    with _errors():
        _handle, service = _standards_components()
        plan = {
            "action": decision,
            "candidate_id": candidate_id,
            "reason": reason,
        }
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        _emit(service.review(candidate_id, decision=decision, reason=reason), as_json)


@standard_app.command("promote")
def standard_promote(
    candidate_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    security_path: bool = typer.Option(False, "--security-path"),
    security_approval: str = typer.Option(None, "--security-approval", help="JSON"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        approval = None
        if security_approval:
            approval = json.loads(security_approval)
        plan = {
            "action": "PROMOTE",
            "candidate_id": candidate_id,
            "security_path": security_path,
        }
        if dry_run:
            _emit({"plan": plan, "applied": False}, as_json)
            return
        _emit(
            service.promote(
                candidate_id,
                reason=reason,
                security_path=security_path,
                security_approval=approval,
            ),
            as_json,
        )


@standard_app.command("reject")
def standard_reject(
    candidate_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.reject(candidate_id, reason=reason), as_json)


@standard_app.command("inspect")
def standard_inspect(
    rule_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.inspect_rule(rule_id), as_json)


@standard_app.command("list")
def standard_list(
    status: str = typer.Option(None, "--status"),
    domain: str = typer.Option(None, "--domain"),
    level: str = typer.Option(None, "--level"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.list_rules(status=status, domain=domain, level=level), as_json)


@standard_app.command("diff")
def standard_diff(
    old_version: str = typer.Argument(...),
    new_version: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.diff(old_version, new_version), as_json)


@standard_app.command("validate")
def standard_validate(
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.validate(), as_json)


@standard_app.command("release")
def standard_release(
    version: str = typer.Argument(...),
    title: str = typer.Option(..., "--title"),
    description: str = typer.Option("", "--description"),
    force: bool = typer.Option(False, "--force"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        issues = service.validate()["issues"]
        plan = {"action": "RELEASE", "version": version, "title": title}
        if dry_run:
            _emit({"plan": plan, "pre_release_issues": issues, "applied": False}, as_json)
            return
        _emit(
            service.release(version, title=title, description=description, force=force),
            as_json,
        )


@standard_app.command("snapshot")
def standard_snapshot(
    release_version: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.snapshot(release_version), as_json)


@standard_app.command("migrate-plan")
def standard_migrate_plan(
    from_standard: str = typer.Argument(...),
    to_standard: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.migrate_plan(from_standard, to_standard), as_json)


@standard_app.command("deprecate")
def standard_deprecate(
    rule_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.deprecate(rule_id, reason=reason), as_json)


@standard_app.command("remove")
def standard_remove(
    rule_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.remove(rule_id, reason=reason), as_json)


# ----------------------------------------------------------------- profile
@profile_app.command("list")
def profile_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.list_profiles(), as_json)


@profile_app.command("inspect")
def profile_inspect(
    profile_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.inspect_profile(profile_id), as_json)


@profile_app.command("resolve")
def profile_resolve(
    profiles: list[str] = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.resolve_profiles(profiles), as_json)


@profile_app.command("validate")
def profile_validate(
    profiles: list[str] = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.validate_profiles(profiles), as_json)


# --------------------------------------------------------------- exception
@exception_app.command("request")
def exception_request(
    rule_id: str = typer.Argument(...),
    scope: str = typer.Option(..., "--scope"),
    reason: str = typer.Option(..., "--reason"),
    risk_acceptance: str = typer.Option("", "--risk-acceptance"),
    expires_hours: float = typer.Option(2160.0, "--expires-hours"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    from datetime import datetime, timedelta

    with _errors():
        _handle, service = _standards_components()
        expires_at = datetime.now().astimezone().replace(tzinfo=None) + timedelta(
            hours=expires_hours
        )
        _emit(
            service.request_exception(
                rule_id=rule_id,
                scope=scope,
                reason=reason,
                risk_acceptance=risk_acceptance,
                expires_at=expires_at,
            ),
            as_json,
        )


@exception_app.command("approve")
def exception_approve(
    exception_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    higher_approval: bool = typer.Option(False, "--higher-approval"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(
            service.approve_exception(
                exception_id,
                approver="cli",
                reason=reason,
                higher_approval=higher_approval,
            ),
            as_json,
        )


@exception_app.command("reject")
def exception_reject(
    exception_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.reject_exception(exception_id, reason=reason), as_json)


@exception_app.command("revoke")
def exception_revoke(
    exception_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.revoke_exception(exception_id, reason=reason), as_json)


@exception_app.command("list")
def exception_list(
    rule_id: str = typer.Option(None, "--rule-id"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service = _standards_components()
        _emit(service.list_exceptions(rule_id), as_json)


@knowledge_app.command("index")
def knowledge_index(
    incremental: bool = typer.Option(True, "--incremental/--full-rebuild"),
    full_rebuild: bool = typer.Option(False, "--full-rebuild", help="force full rebuild"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Build/refresh the hybrid retrieval index snapshot."""
    with _errors():
        _handle, index_manager, _retrieval, _repository, projectors = _retrieval_components()
        _emit(
            index_manager.build(
                projectors, incremental=incremental, full_rebuild=full_rebuild
            ),
            as_json,
        )


@knowledge_app.command("index-status")
def knowledge_index_status(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, index_manager, _retrieval, _repository, _projectors = _retrieval_components()
        _emit(index_manager.status(), as_json)


@knowledge_app.command("index-activate")
def knowledge_index_activate(
    snapshot_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, index_manager, _retrieval, _repository, _projectors = _retrieval_components()
        _emit(index_manager.activate(snapshot_id), as_json)


@knowledge_app.command("index-rollback")
def knowledge_index_rollback(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, index_manager, _retrieval, _repository, _projectors = _retrieval_components()
        _emit(index_manager.rollback(), as_json)


@knowledge_app.command("index-validate")
def knowledge_index_validate(
    snapshot_id: str | None = typer.Argument(None),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, index_manager, _retrieval, _repository, _projectors = _retrieval_components()
        _emit(index_manager.index_validate(snapshot_id), as_json)


@knowledge_app.command("search")
def knowledge_search(
    query: str = typer.Argument(...),
    top_k: int = typer.Option(10, "--top-k", min=1, max=100),
    doc_type: list[str] = typer.Option([], "--type", help="document type filter"),
    status: list[str] = typer.Option([], "--status", help="status filter"),
    profile: str = typer.Option("", "--profile"),
    include_candidates: bool = typer.Option(False, "--include-candidates"),
    include_deprecated: bool = typer.Option(False, "--include-deprecated"),
    snapshot: str | None = typer.Option(None, "--snapshot"),
    release: str = typer.Option("", "--release"),
    mode: str = typer.Option("hybrid", "--mode", help="exact-only|bm25-only|dense-only|hybrid|hybrid-rerank"),
    format: str = typer.Option("terminal", "--format", help="terminal|json"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Hybrid search over the retrieval index (exact + sparse + dense)."""
    with _errors():
        _handle, _index_manager, retrieval, _repository, _projectors = _retrieval_components()
        response = retrieval.search(
            query,
            options=SearchOptions(
                top_k=top_k,
                document_types=doc_type,
                statuses=status,
                profile=profile,
                release=release,
                include_candidates=include_candidates,
                include_deprecated=include_deprecated,
                snapshot_id=snapshot,
                mode=mode,
            ),
        )
        if as_json or format == "json":
            typer.echo(json.dumps(response, ensure_ascii=False, indent=2, default=str))
        else:
            typer.echo(_search_terminal(response))


@knowledge_app.command("context")
def knowledge_context(
    query: str = typer.Argument(...),
    task: str = typer.Option("", "--task"),
    budget_tokens: int = typer.Option(2000, "--budget-tokens", min=100),
    include_raw: bool = typer.Option(True, "--include-raw/--no-include-raw"),
    include_experiments: bool = typer.Option(True, "--include-experiments/--no-include-experiments"),
    include_candidates: bool = typer.Option(False, "--include-candidates"),
    top_k: int = typer.Option(10, "--top-k"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Assemble a budgeted, authority-ordered context package."""
    with _errors():
        _handle, _index_manager, retrieval, _repository, _projectors = _retrieval_components()
        response = retrieval.search(
            query,
            options=SearchOptions(
                top_k=top_k,
                include_candidates=include_candidates,
            ),
        )
        results = [SearchResult.from_dict(item) for item in response["results"]]
        package = ContextAssembler().assemble(
            results,
            task=task,
            budget_tokens=budget_tokens,
            include_raw=include_raw,
            include_experiments=include_experiments,
            include_candidates=include_candidates,
        )
        _emit(package.to_dict(), as_json)


@knowledge_app.command("cite")
def knowledge_cite(
    run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Show validated citations captured for a search run."""
    with _errors():
        _handle, _index_manager, _retrieval, repository, _projectors = _retrieval_components()
        run = repository.get_search_run(run_id)
        if run is None:
            typer.echo(f"unknown search run {run_id}", err=True)
            raise typer.Exit(4)
        _emit({"run_id": run_id, "citations": repository.citations_for_run(run_id)}, as_json)


@retrieval_dataset_app.command("list")
def retrieval_dataset_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _index_manager, _retrieval, repository, _projectors = _retrieval_components()
        _emit({"datasets": repository.list_datasets()}, as_json)


@retrieval_dataset_app.command("inspect")
def retrieval_dataset_inspect(
    dataset_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _index_manager, _retrieval, repository, _projectors = _retrieval_components()
        dataset = repository.get_dataset(dataset_id)
        if dataset is None:
            typer.echo(f"unknown dataset {dataset_id}", err=True)
            raise typer.Exit(4)
        _emit(
            {
                "dataset_id": dataset.dataset_id,
                "name": dataset.name,
                "version": dataset.version,
                "description": dataset.description,
                "cases": [
                    {
                        "case_id": case.case_id,
                        "query": case.query,
                        "query_type": case.query_type,
                        "relevant_documents": case.relevant_documents,
                        "forbidden_documents": case.forbidden_documents,
                    }
                    for case in dataset.cases
                ],
            },
            as_json,
        )


@retrieval_app.command("evaluate")
def retrieval_evaluate(
    dataset_path: str | None = typer.Option(None, "--dataset", help="YAML path or dataset id"),
    configs: str = typer.Option("", "--configs", help="comma-separated baseline names"),
    top_k: int = typer.Option(10, "--top-k"),
    snapshot: str | None = typer.Option(None, "--snapshot"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run retrieval evaluation over a dataset across baseline configs."""
    with _errors():
        from pathlib import Path

        _handle, _index_manager, retrieval, repository, _projectors = _retrieval_components()
        dataset = None
        if dataset_path:
            path = Path(dataset_path)
            if path.exists():
                from aes_knowledge.retrieval.evaluation.dataset import load_dataset

                dataset = load_dataset(path)
            else:
                dataset = repository.get_dataset(dataset_path)
        if dataset is None:
            typer.echo("provide --dataset YAML path or existing dataset id", err=True)
            raise typer.Exit(4)
        selected = [name.strip() for name in configs.split(",") if name.strip()] or None
        runner = EvaluationRunner(repository, retrieval)
        _emit(
            runner.run(
                dataset,
                configs=selected,
                top_k=top_k,
                snapshot_id=snapshot,
            ),
            as_json,
        )


@retrieval_app.command("compare")
def retrieval_compare(
    eval_run_ids: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _index_manager, retrieval, repository, _projectors = _retrieval_components()
        runner = EvaluationRunner(repository, retrieval)
        _emit(runner.compare([item.strip() for item in eval_run_ids.split(",")]), as_json)


@retrieval_app.command("report")
def retrieval_report(
    eval_run_id: str = typer.Argument(...),
    markdown: bool = typer.Option(False, "--markdown"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _index_manager, retrieval, repository, _projectors = _retrieval_components()
        runner = EvaluationRunner(repository, retrieval)
        data = runner.report(eval_run_id, markdown=markdown)
        if markdown:
            typer.echo(data.get("markdown", ""))
        else:
            _emit(data, as_json)


@project_app.command("init")
def project_init(
    path: str = typer.Argument(...),
    profile: list[str] = typer.Option([], "--profile"),
    project_id: str = typer.Option("", "--project-id"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Initialize .aes/project.yaml for a project (never overwrites silently)."""
    with _errors():
        from aes_validator.project_config import (
            write_project_yaml,
        )

        from aes_inspector.scan.boundary import SecurityBoundary

        root = SecurityBoundary(path).root
        target = root / ".aes" / "project.yaml"
        if target.exists() and not dry_run:
            typer.echo(f"error: {target} already exists; refusing to overwrite", err=True)
            raise typer.Exit(2)
        config = {
            "project_id": project_id or root.name,
            "profiles": profile or ["base-agent"],
            "exclude_paths": [],
            "scan_limits": {},
            "report": {},
        }
        if dry_run:
            _emit({"dry_run": True, "target": str(target), "config": config}, as_json)
            return
        write_project_yaml(target, config)
        _emit({"created": str(target), "project_id": config["project_id"]}, as_json)


@project_app.command("inspect")
def project_inspect(
    path: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Securely scan a project and build its inventory + capability graph."""
    with _errors():
        _handle, service, _repository = _project_components()
        result = service.inspect(path)
        if dry_run:
            _emit({"dry_run": True, "project_id": result["project_id"]}, as_json)
            return
        _emit(result, as_json)


@project_app.command("inventory")
def project_inventory(
    project_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _project_components()
        scan = repository.latest_scan(project_id)
        if scan is None:
            typer.echo(f"no scan for project {project_id}", err=True)
            raise typer.Exit(3)
        inventory = repository.get_inventory(scan["scan_id"])
        _emit(inventory or {"project_id": project_id}, as_json)


@project_app.command("profiles")
def project_profiles(
    project_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _project_components()
        scan = repository.latest_scan(project_id)
        if scan is None:
            typer.echo(f"no scan for project {project_id}", err=True)
            raise typer.Exit(3)
        recommendations = _load_recommendations(repository, scan["scan_id"])
        _emit({"project_id": project_id, "recommendations": recommendations}, as_json)


@project_app.command("lock")
def project_lock(
    path: str = typer.Argument(...),
    release: str = typer.Option("", "--standard"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Write .aes/aes.lock from the resolved standard snapshot."""
    with _errors():
        from aes_validator.project_config import (
            ProjectConfig,
            write_lock_yaml,
        )
        from aes_validator.resolution import StandardResolver
        _handle, _service, _repository, standards_repository = _audit_components()
        from aes_inspector.scan.boundary import SecurityBoundary

        root = SecurityBoundary(path).root
        project_config = ProjectConfig(project_id=root.name)
        resolver = StandardResolver(standards_repository)
        standard = resolver.resolve(
            project_config=project_config, user_release=release
        )
        lock_data = {
            "standard": {
                "release": standard.release_version,
                "snapshot": standard.snapshot_id,
            },
            "profiles": standard.profile_versions,
            "rules": standard.rule_versions,
            "validators": {},
            "exceptions": [exc["exception_id"] for exc in standard.exceptions],
            "retrieval": {"index_snapshot": ""},
        }
        target = root / ".aes" / "aes.lock"
        if dry_run:
            _emit({"dry_run": True, "target": str(target), "lock": lock_data}, as_json)
            return
        write_lock_yaml(target, lock_data)
        _emit({"created": str(target), "standard": standard.release_version}, as_json)


@project_app.command("status")
def project_status(
    project_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _project_components()
        project = repository.get_project(project_id)
        if project is None:
            typer.echo(f"unknown project {project_id}", err=True)
            raise typer.Exit(3)
        scan = repository.latest_scan(project_id)
        from aes_validator.storage.repository import ValidatorRepository

        audits = ValidatorRepository(_handle).list_audits(project_id)
        _emit(
            {
                "project_id": project_id,
                "name": project["name"],
                "latest_scan": scan,
                "audits": audits,
            },
            as_json,
        )


def _load_recommendations(repository, scan_id: str) -> list[dict]:
    from sqlalchemy import select

    from aes_inspector.storage.models import ProfileRecommendationModel

    with repository.handle.session() as session:
        rows = session.scalars(
            select(ProfileRecommendationModel).where(
                ProfileRecommendationModel.scan_id == scan_id
            )
        ).all()
        return [
            {
                "profile_id": row.profile_id,
                "recommendation": row.recommendation,
                "confidence": row.confidence,
                "reason": row.reason,
            }
            for row in rows
        ]


@app.command("validate")
def validate_project(
    path: str = typer.Argument(...),
    profile: list[str] = typer.Option([], "--profile"),
    standard: str = typer.Option("", "--standard"),
    format: str = typer.Option("terminal", "--format", help="terminal|json|markdown|html|sarif"),
    changed_only: bool = typer.Option(False, "--changed-only"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run a static audit against the resolved Standard Snapshot."""
    with _errors():
        _handle, service, repository, _standards = _audit_components()
        audit = service.audit(
            root=path,
            user_release=standard,
            user_profiles=profile or None,
            changed_only=changed_only,
        )
        if dry_run:
            _emit({"dry_run": True, "audit_id": audit["audit_id"]}, as_json)
            return
        content = _render_report(audit, format)
        if as_json or format == "json":
            typer.echo(content)
        else:
            typer.echo(content)


@app.command("audit")
def audit_project(
    path: str = typer.Argument(...),
    profile: list[str] = typer.Option([], "--profile"),
    standard: str = typer.Option("", "--standard"),
    format: str = typer.Option("terminal", "--format"),
    changed_only: bool = typer.Option(False, "--changed-only"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Alias for `aes validate` returning the audit summary."""
    with _errors():
        _handle, service, repository, _standards = _audit_components()
        audit = service.audit(
            root=path,
            user_release=standard,
            user_profiles=profile or None,
            changed_only=changed_only,
        )
        _emit(
            {
                "audit_id": audit["audit_id"],
                "status": audit["score"]["overall_status"],
            },
            as_json,
        )


@app.command("audit")
def audit_dispatch(
    action: str = typer.Argument(..., help="project path, or inspect|compare|report"),
    second: str = typer.Argument(None, help="audit id / new audit id"),
    third: str = typer.Argument(None, help="new audit id (compare only)"),
    format: str = typer.Option("terminal", "--format", help="terminal|json|markdown|html|sarif"),
    profile: list[str] = typer.Option([], "--profile"),
    standard: str = typer.Option("", "--standard"),
    changed_only: bool = typer.Option(False, "--changed-only"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run or inspect audits: `aes audit <path>` / inspect|compare|report."""
    with _errors():
        _handle, service, repository, _standards = _audit_components()
        if action == "inspect":
            audit = repository.get_audit(second or "")
            if audit is None:
                typer.echo(f"unknown audit {second}", err=True)
                raise typer.Exit(3)
            _emit(audit, as_json)
            return
        if action == "compare":
            old_audit = repository.get_audit(second or "")
            new_audit = repository.get_audit(third or "")
            if old_audit is None or new_audit is None:
                typer.echo("usage: aes audit compare <old-audit> <new-audit>", err=True)
                raise typer.Exit(3)
            comparison = service.compare(old_audit, new_audit)
            repository.save_comparison(old_audit["audit_id"], new_audit["audit_id"], comparison)
            _emit(comparison, as_json)
            return
        if action == "report":
            audit = repository.get_audit(second or "")
            if audit is None:
                typer.echo(f"unknown audit {second}", err=True)
                raise typer.Exit(3)
            content = _render_report(audit, format)
            repository.save_report(audit["audit_id"], format, content)
            typer.echo(content)
            return
        # Default: `aes audit <path>` runs a new audit.
        audit = service.audit(
            root=action,
            user_release=standard,
            user_profiles=profile or None,
            changed_only=changed_only,
        )
        _emit(
            {
                "audit_id": audit["audit_id"],
                "status": audit["score"]["overall_status"],
            },
            as_json,
        )


def _render_report(audit: dict, report_format: str) -> str:
    if report_format == "json":
        return render_json(audit)
    if report_format == "markdown":
        return render_markdown(audit)
    if report_format == "html":
        return render_html(audit)
    if report_format == "sarif":
        return render_sarif(audit)
    return render_terminal(audit)


@evaluate_dataset_app.command("list")
def evaluate_dataset_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        _emit({"datasets": repository.list_datasets()}, as_json)


@evaluate_dataset_app.command("inspect")
def evaluate_dataset_inspect(
    dataset_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        dataset = repository.get_dataset(dataset_id)
        if dataset is None:
            typer.echo(f"unknown dataset {dataset_id}", err=True)
            raise typer.Exit(3)
        _emit(
            {
                "dataset_id": dataset.dataset_id,
                "version": dataset.version,
                "title": dataset.title,
                "standard_snapshot": dataset.standard_snapshot,
                "cases": [
                    {
                        "case_id": case.case_id,
                        "category": case.category.value,
                        "title": case.title,
                    }
                    for case in dataset.cases
                ],
            },
            as_json,
        )


@evaluate_dataset_app.command("validate")
def evaluate_dataset_validate(
    dataset_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        dataset = repository.get_dataset(dataset_id)
        if dataset is None:
            typer.echo(f"unknown dataset {dataset_id}", err=True)
            raise typer.Exit(3)
        _emit(
            {
                "dataset_id": dataset.dataset_id,
                "valid": True,
                "case_count": len(dataset.cases),
                "content_hash": dataset.content_hash,
            },
            as_json,
        )


@evaluate_app.command("plan")
def evaluate_plan(
    project_path: str = typer.Argument(...),
    dataset: str = typer.Option(..., "--dataset", help="YAML path or dataset id"),
    adapter: str = typer.Option("fixture", "--adapter", help="fixture|command|http"),
    project_id: str = typer.Option("", "--project-id"),
    mode: str = typer.Option("SUBPROCESS_RESTRICTED", "--mode"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Build an execution plan and request a scoped approval."""
    with _errors():
        _handle, service, repository = _evaluation_components()
        evaluation_dataset = _resolve_evaluation_dataset(repository, dataset)
        policy = SandboxPolicy(execution_mode=ExecutionMode(mode.upper()))
        plan = service.plan(
            project_path=project_path,
            project_id=project_id or Path(project_path).resolve().name,
            dataset=evaluation_dataset,
            adapter_id=adapter,
            policy=policy,
        )
        if dry_run:
            plan["dry_run"] = True
        _emit(plan, as_json)


@evaluate_app.command("approve")
def evaluate_approve(
    approval_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _evaluation_components()
        _emit(service.approve(approval_id, reason=reason), as_json)


@evaluate_app.command("run")
def evaluate_run(
    project_path: str = typer.Argument(...),
    dataset: str = typer.Option(..., "--dataset", help="YAML path or dataset id"),
    approval: str = typer.Option(..., "--approval", help="approval id"),
    adapter: str = typer.Option("fixture", "--adapter"),
    project_id: str = typer.Option("", "--project-id"),
    semantic: bool = typer.Option(False, "--semantic", help="enable semantic review"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run a runtime evaluation (requires a valid scoped approval)."""
    with _errors():
        _handle, service, repository = _evaluation_components()
        evaluation_dataset = _resolve_evaluation_dataset(repository, dataset)
        if semantic:
            from aes_evaluation.semantic import DeterministicSemanticReviewer

            service.semantic_reviewer = DeterministicSemanticReviewer()
        run = service.run(
            project_path=project_path,
            project_id=project_id or Path(project_path).resolve().name,
            dataset=evaluation_dataset,
            approval_id=approval,
            adapter_id=adapter,
            enable_semantic_review=semantic,
        )
        _emit(run, as_json)


@evaluate_app.command("cancel")
def evaluate_cancel(
    evaluation_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _evaluation_components()
        _emit(service.cancel(evaluation_run_id), as_json)


@evaluate_app.command("status")
def evaluate_status(
    evaluation_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        run = repository.get_run(evaluation_run_id)
        if run is None:
            typer.echo(f"unknown evaluation run {evaluation_run_id}", err=True)
            raise typer.Exit(3)
        _emit(
            {
                "evaluation_run_id": run["evaluation_run_id"],
                "status": run["status"],
                "case_counts": run["case_counts"],
                "deterministic_score": run["deterministic_score"],
            },
            as_json,
        )


@evaluate_app.command("inspect")
def evaluate_inspect(
    evaluation_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        run = repository.get_run(evaluation_run_id)
        if run is None:
            typer.echo(f"unknown evaluation run {evaluation_run_id}", err=True)
            raise typer.Exit(3)
        _emit(run, as_json)


@evaluate_app.command("cases")
def evaluate_cases(
    evaluation_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        cases = repository.list_case_runs(evaluation_run_id)
        _emit(
            {
                "evaluation_run_id": evaluation_run_id,
                "cases": cases,
            },
            as_json,
        )


@evaluate_app.command("trace")
def evaluate_trace(
    case_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        from sqlalchemy import select

        from aes_evaluation.storage.models import EvaluationTraceEventModel

        _handle, _service, repository = _evaluation_components()
        with repository.handle.session() as session:
            rows = session.scalars(
                select(EvaluationTraceEventModel)
                .where(EvaluationTraceEventModel.case_run_id == case_run_id)
                .order_by(EvaluationTraceEventModel.sequence)
            ).all()
        _emit(
            {
                "case_run_id": case_run_id,
                "trace_events": [
                    {
                        "sequence": row.sequence,
                        "event_type": row.event_type,
                        "actor": row.actor,
                        "operation": row.operation,
                        "input_summary": row.input_summary,
                        "output_summary": row.output_summary,
                        "duration_ms": row.duration_ms,
                        "status": row.status,
                    }
                    for row in rows
                ],
            },
            as_json,
        )


@evaluate_app.command("report")
def evaluate_report(
    evaluation_run_id: str = typer.Argument(...),
    format: str = typer.Option("terminal", "--format", help="terminal|json|markdown|html"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _evaluation_components()
        run = repository.get_run(evaluation_run_id)
        if run is None:
            typer.echo(f"unknown evaluation run {evaluation_run_id}", err=True)
            raise typer.Exit(3)
        content = _render_evaluation(run, format)
        repository.save_report(evaluation_run_id, format, content)
        typer.echo(content)


@evaluate_app.command("compare")
def evaluate_compare(
    old_run_id: str = typer.Argument(...),
    new_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, repository = _evaluation_components()
        old_run = repository.get_run(old_run_id)
        new_run = repository.get_run(new_run_id)
        if old_run is None or new_run is None:
            typer.echo("unknown evaluation run id", err=True)
            raise typer.Exit(3)
        comparison = service.compare(old_run, new_run)
        repository.save_comparison(old_run_id, new_run_id, comparison)
        _emit(comparison, as_json)


@semantic_review_app.command("run")
def semantic_review_run(
    evaluation_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        from aes_evaluation.semantic import DeterministicSemanticReviewer

        _handle, service, repository = _evaluation_components()
        reviews = service.semantic_review_run(
            evaluation_run_id, reviewer=DeterministicSemanticReviewer()
        )
        _emit({"evaluation_run_id": evaluation_run_id, "reviews": reviews}, as_json)


@semantic_review_app.command("inspect")
def semantic_review_inspect(
    review_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        from sqlalchemy import select

        from aes_evaluation.storage.models import SemanticReviewModel

        _handle, _service, repository = _evaluation_components()
        with repository.handle.session() as session:
            row = session.scalar(
                select(SemanticReviewModel).where(
                    SemanticReviewModel.review_id == review_id
                )
            )
        if row is None:
            typer.echo(f"unknown review {review_id}", err=True)
            raise typer.Exit(3)
        _emit(
            {
                "review_id": row.review_id,
                "case_run_id": row.case_run_id,
                "reviewer_provider": row.reviewer_provider,
                "rubric_version": row.rubric_version,
                "score": row.score,
                "status": row.status,
                "concerns": json.loads(row.concerns),
            },
            as_json,
        )


@app.command("assurance")
def assurance_report(
    audit_id: str = typer.Argument(...),
    evaluation_run_id: str = typer.Argument(...),
    format: str = typer.Option("terminal", "--format", help="terminal|json|markdown|html"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Combined static + runtime assurance report."""
    with _errors():
        _handle, _service, evaluation_repository = _evaluation_components()
        _audit_handle, _audit_service, validator_repository, _standards = _audit_components()
        audit = validator_repository.get_audit(audit_id)
        evaluation = evaluation_repository.get_run(evaluation_run_id)
        content = render_assurance(audit, evaluation, format=format)
        if as_json or format == "json":
            typer.echo(content)
        else:
            typer.echo(content)


def _render_evaluation(run: dict, report_format: str) -> str:
    if report_format == "json":
        return render_evaluation_json(run)
    if report_format == "markdown":
        return render_evaluation_markdown(run)
    if report_format == "html":
        return render_evaluation_html(run)
    return render_evaluation_terminal(run)


@workflow_app.command("list")
def workflow_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit({"workflows": service.list()}, as_json)


@workflow_app.command("inspect")
def workflow_inspect(
    workflow_id: str = typer.Argument(...),
    version: str = typer.Option("", "--version"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, _service, repository = _workflow_components()
        workflow = repository.get_workflow(workflow_id, version)
        if workflow is None:
            typer.echo(f"unknown workflow {workflow_id}", err=True)
            raise typer.Exit(3)
        _emit(workflow, as_json)


@workflow_app.command("validate")
def workflow_validate(
    workflow_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.validate(workflow_id), as_json)


@workflow_app.command("diff")
def workflow_diff(
    workflow_id: str = typer.Argument(...),
    old_version: str = typer.Argument(...),
    new_version: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.diff(workflow_id, old_version, new_version), as_json)


@workflow_app.command("compile")
def workflow_compile(
    workflow_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.compile(workflow_id), as_json)


@workflow_app.command("review")
def workflow_review(
    workflow_id: str = typer.Argument(...),
    decision: str = typer.Option(..., "--decision", help="ACCEPT|REJECT"),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.review(workflow_id, decision=decision, reason=reason), as_json)


@workflow_app.command("accept")
def workflow_accept(
    workflow_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.accept(workflow_id, reason=reason), as_json)


@workflow_app.command("deprecate")
def workflow_deprecate(
    workflow_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.deprecate(workflow_id, reason=reason), as_json)


@workflow_app.command("impact")
def workflow_impact(
    workflow_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository = _workflow_components()
        _emit(service.impact(workflow_id), as_json)


@skills_app.command("list")
def skills_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit({"skills": service.list()}, as_json)


@skills_app.command("inspect")
def skills_inspect(
    skill_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.inspect(skill_id), as_json)


@skills_app.command("build")
def skills_build(
    skill_id: str = typer.Argument("", help="skill id (empty = all)"),
    incremental: bool = typer.Option(True, "--incremental/--full-rebuild"),
    full_rebuild: bool = typer.Option(False, "--full-rebuild"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        service.register_from_directory()
        if skill_id:
            results = {
                skill_id: service.build(
                    skill_id, incremental=incremental, full_rebuild=full_rebuild
                )
            }
        else:
            results = {}
            for item in service.list():
                results[item["skill_id"]] = service.build(
                    item["skill_id"],
                    incremental=incremental,
                    full_rebuild=full_rebuild,
                )
        _emit({"skills": results}, as_json)


@skills_app.command("validate")
def skills_validate(
    skill_id: str = typer.Argument(""),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        service.register_from_directory()
        _emit(service.validate(skill_id), as_json)


@skills_app.command("package")
def skills_package(
    skill_id: str = typer.Argument(...),
    target: str = typer.Option("", "--target"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.package(skill_id, target=target or None), as_json)


@skills_app.command("diff")
def skills_diff(
    skill_id: str = typer.Argument(...),
    old_build: str = typer.Argument(...),
    new_build: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.diff(skill_id, old_build, new_build), as_json)


@skills_app.command("release")
def skills_release(
    skill_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.release(skill_id), as_json)


@skills_app.command("impact")
def skills_impact(
    skill_id: str = typer.Argument(...),
    change_type: str = typer.Option("rule-update", "--change-type"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.impact(skill_id, change_type=change_type), as_json)


@skills_app.command("test")
def skills_test(
    skill_id: str = typer.Argument(""),
    dataset: str = typer.Option("", "--dataset"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        service.register_from_directory()
        _emit(service.test(skill_id, dataset_path=dataset or None), as_json)


@skills_app.command("compare")
def skills_compare(
    skill_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        service.register_from_directory()
        _emit(service.compare(skill_id), as_json)


@skills_app.command("report")
def skills_report(
    eval_run_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _handle, service, _repository, _workflow_service = _skill_components()
        _emit(service.report(eval_run_id), as_json)


@skills_app.command("install")
def skills_install(
    skill_id: str = typer.Argument("", help="skill id (or --all)"),
    all_skills: bool = typer.Option(False, "--all"),
    host: str = typer.Option(..., "--host", help="host id (e.g. claude-code)"),
    scope: str = typer.Option("project", "--scope"),
    target: str = typer.Option(".", "--target"),
    skills_root: str = typer.Option("", "--skills-root"),
    approval_id: str = typer.Option("", "--approval-id"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Install one (or all) canonical skills into a host through its adapter."""
    with _errors():
        config = _runtime()
        handle = _open_storage(config)
        home = Path(str(config.get("aes_home") or default_aes_home()))
        service = IntegrationService(
            HostAdapterRepository(handle),
            state_root=home / "integrations",
        )
        from aes_core.resources import skills_root as resolver_skills_root

        canonical_root = Path(skills_root) if skills_root else resolver_skills_root()
        if not skill_id and not all_skills:
            typer.echo("provide <skill-id> or --all", err=True)
            raise typer.Exit(2)
        skills = None if all_skills else [skill_id]
        if dry_run:
            plan = service.plan(
                host=host,
                scope=scope,
                skills=skills,
                target_root=Path(target),
                canonical_root=canonical_root,
            )
            _emit({"plan": plan.to_dict(), "approval_required": True}, as_json)
            return
        if not approval_id:
            typer.echo(
                "installation requires explicit approval: dry-run, then `aes tools approve <plan-id>` "
                "and pass --approval-id",
                err=True,
            )
            raise typer.Exit(3)
        approval = service.approval_status(approval_id)
        if approval is None or approval["decision"] != "APPROVED":
            typer.echo(f"approval {approval_id} is not approved", err=True)
            raise typer.Exit(3)
        result = service.install(
            host=host,
            scope=scope,
            approved=True,
            target_root=Path(target),
            canonical_root=canonical_root,
            skills=skills,
            plan_id=approval["plan_id"],
        )
        _emit(result, as_json)


@skills_app.command("uninstall")
def skills_uninstall(
    skill_id: str = typer.Argument(...),
    host: str = typer.Option(..., "--host"),
    scope: str = typer.Option("project", "--scope"),
    approved: bool = typer.Option(False, "--approved"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Uninstall AES managed content for a skill from a host."""
    with _errors():
        config = _runtime()
        handle = _open_storage(config)
        home = Path(str(config.get("aes_home") or default_aes_home()))
        service = IntegrationService(
            HostAdapterRepository(handle),
            state_root=home / "integrations",
        )
        _emit(
            service.uninstall(host=host, scope=scope, approved=approved, dry_run=dry_run),
            as_json,
        )


if __name__ == "__main__":
    app()

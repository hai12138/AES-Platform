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
from aes_storage.engine import StorageHandle, create_engine, is_initialized, open_storage
from aes_storage.migrate import upgrade_to_head

app = typer.Typer(name="aes", help="AES Lab - Agent Engineering Standard Laboratory")
book_app = typer.Typer(help="Book Compiler: deterministic snapshot -> Source Block pipeline")
app.add_typer(book_app, name="book")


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
    if isinstance(data, dict) and "status" in data:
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


if __name__ == "__main__":
    app()

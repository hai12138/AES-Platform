"""AES Lab S0 development toolchain CLI."""

from __future__ import annotations

from pathlib import Path

import typer

from aes_dev.validators import (
    architecture,
    doc_links,
    milestones,
    release_docs,
    schemas,
    traceability,
)

app = typer.Typer(
    name="aes-dev",
    help="AES Lab development toolchain: validates schemas, doc links, architecture, milestones and traceability.",
)

# packages/aes-dev/src/aes_dev/cli.py -> parents[4] == repository root
DEFAULT_ROOT = Path(__file__).resolve().parents[4]


def _report(title: str, errors: list[str]) -> None:
    if errors:
        typer.echo(f"[FAIL] {title}: {len(errors)} error(s)")
        for error in errors:
            typer.echo(f"  - {error}")
        raise typer.Exit(1)
    typer.echo(f"[OK] {title}")


@app.command("validate-schemas")
def validate_schemas(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Load every public schema and verify valid/invalid examples behave as contracted."""
    _report("validate-schemas", schemas.validate_schemas(root))


@app.command("validate-doc-links")
def validate_doc_links(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Verify every relative link in Markdown files resolves to an existing file."""
    _report("validate-doc-links", doc_links.validate_doc_links(root))


@app.command("validate-architecture")
def validate_architecture(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Verify the module dependency graph is acyclic and the monorepo skeleton matches the final architecture."""
    _report("validate-architecture", architecture.validate_architecture(root))


@app.command("validate-milestones")
def validate_milestones(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Verify MILESTONES.md covers S0-S13 with deliverables, acceptance criteria and no-MVP constraints."""
    _report("validate-milestones", milestones.validate_milestones(root))


@app.command("validate-traceability-model")
def validate_traceability_model(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Verify the evidence graph, processing chain and schema traceability fields are complete."""
    _report("validate-traceability-model", traceability.validate_traceability_model(root))


@app.command("validate-release-docs")
def validate_release_docs(
    root: Path = typer.Option(DEFAULT_ROOT, "--root", help="Repository root"),
) -> None:
    """Verify release documentation: links, anchors, CLI commands, assets,
    version, compatibility status, absolute paths, secrets, README navigation
    and code block formatting."""
    _report("validate-release-docs", release_docs.validate_release_docs(root))


if __name__ == "__main__":
    app()

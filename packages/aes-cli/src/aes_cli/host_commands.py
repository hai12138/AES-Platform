"""S11 CLI commands: aes mcp, aes tools, aes adapters."""

from __future__ import annotations

import asyncio
import json
import socket
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import typer

from aes_adapters.adapters import ADAPTERS, HostArtifactCompiler, parse_skill_dir
from aes_adapters.service import IntegrationService
from aes_adapters.storage.repository import HostAdapterRepository
from aes_core.config.model import default_aes_home
from aes_core.config.runtime import RuntimeConfig
from aes_core.errors import AesError
from aes_mcp.server import MCPServer, serve_http
from aes_mcp.services import default_services
from aes_mcp.storage.repository import McpRepository
from aes_storage.engine import create_engine, is_initialized, open_storage
from aes_storage.migrate import upgrade_to_head

mcp_app = typer.Typer(help="AES MCP Server (S11)")
tools_app = typer.Typer(help="Coding Agent Host integration (S11)")
adapters_app = typer.Typer(help="Host Adapters (S11)")


def _runtime() -> RuntimeConfig:
    return RuntimeConfig.from_defaults()


def _open_storage(config: RuntimeConfig):
    url = str(config.get("storage_url"))
    if not is_initialized(create_engine(url)):
        upgrade_to_head(url)
    return open_storage(url)


def _mcp_components(
    *,
    skills_root: str = "",
    workflows_root: str = "",
    output_root: str = "",
    project_roots: list[str] | None = None,
):
    config = _runtime()
    handle = _open_storage(config)
    from aes_core.resources import skills_root as resolver_skills_root
    from aes_core.resources import workflows_root as resolver_workflows_root

    skills_root_path = Path(skills_root) if skills_root else resolver_skills_root()
    workflows_root_path = Path(workflows_root) if workflows_root else resolver_workflows_root()
    output_root_path = Path(output_root) if output_root else None
    state_root = Path(str(config.get("aes_home") or default_aes_home())) / "integrations"
    integration = IntegrationService(
        HostAdapterRepository(handle),
        state_root=state_root,
    )
    services = default_services(
        handle,
        skills_root=skills_root_path,
        workflows_root=workflows_root_path,
        output_root=output_root_path,
        integration_backend=integration,
    )
    services.register_workflows_and_skills()
    server = MCPServer(
        services,
        allowed_roots=[Path(p) for p in (project_roots or [])],
        host="cli",
        adapter="cli",
    )
    return handle, services, server, integration


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        typer.echo(_terminal(data))


def _terminal(data: Any) -> str:
    if isinstance(data, dict):
        return json.dumps(data, ensure_ascii=False, indent=2, default=str)
    return str(data)


@contextmanager
def _errors() -> Any:
    try:
        yield
    except AesError as exc:
        typer.echo(f"error: {exc.message}", err=True)
        raise typer.Exit(1)
    except (ValueError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2)


# ------------------------------------------------------------------ aes mcp


@mcp_app.command("serve")
def mcp_serve(
    transport: str = typer.Option("stdio", "--transport", help="stdio|http"),
    port: int = typer.Option(8765, "--port"),
    host: str = typer.Option("127.0.0.1", "--host"),
    token: str = typer.Option("", "--token", help="local HTTP auth token (not logged)"),
    project_root: list[str] = typer.Option([], "--project-root"),
    skills_root: str = typer.Option("", "--skills-root"),
    workflows_root: str = typer.Option("", "--workflows-root"),
    output_root: str = typer.Option("", "--output-root"),
) -> None:
    """Serve the AES MCP server over stdio or streamable HTTP."""
    with _errors():
        _handle, _services, server, _integration = _mcp_components(
            skills_root=skills_root,
            workflows_root=workflows_root,
            output_root=output_root,
            project_roots=project_root,
        )
        if transport == "stdio":
            asyncio.run(server.serve_stdio())
        elif transport == "http":
            if host not in ("127.0.0.1", "localhost", "::1"):
                typer.echo(
                    f"refusing to bind to {host!r}; use 127.0.0.1 (public exposure is out of scope)",
                    err=True,
                )
                raise typer.Exit(2)
            with socket.socket() as probe:
                if probe.connect_ex((host, port)) == 0:
                    typer.echo(f"port {port} is already in use", err=True)
                    raise typer.Exit(2)
            asyncio.run(serve_http(server, host=host, port=port, token=token))
        else:
            typer.echo(f"unknown transport {transport!r}", err=True)
            raise typer.Exit(2)


@mcp_app.command("status")
def mcp_status(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit(server.protocol_check(), as_json)


@mcp_app.command("tools")
def mcp_tools(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit({"tools": server.tool_registry.list()}, as_json)


@mcp_app.command("resources")
def mcp_resources(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit({"resources": server.resource_registry.list()}, as_json)


@mcp_app.command("prompts")
def mcp_prompts(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit({"prompts": server.prompt_registry.list()}, as_json)


@mcp_app.command("doctor")
def mcp_doctor(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit(server.doctor(), as_json)


@mcp_app.command("protocol-check")
def mcp_protocol_check(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _handle, _services, server, _integration = _mcp_components()
        _emit(server.protocol_check(), as_json)


# ----------------------------------------------------------------- aes tools


def _integration_service() -> IntegrationService:
    config = _runtime()
    handle = _open_storage(config)
    state_root = Path(str(config.get("aes_home") or default_aes_home())) / "integrations"
    return IntegrationService(HostAdapterRepository(handle), state_root=state_root)


@tools_app.command("detect")
def tools_detect(
    host: str = typer.Argument("", help="host id (empty = all)"),
    allow_real: bool = typer.Option(False, "--allow-real", help="opt-in real host probing"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        service = _integration_service()
        service.detector.allow_real = allow_real
        _emit(service.detect(host or ""), as_json)


@tools_app.command("capabilities")
def tools_capabilities(
    host: str = typer.Argument(...),
    surface: str = typer.Option("", "--surface"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().capabilities(host, surface), as_json)


@tools_app.command("status")
def tools_status(
    host: str = typer.Argument(""),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().status(host), as_json)


@tools_app.command("doctor")
def tools_doctor(
    host: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        service = _integration_service()
        _emit(
            {
                "host": host,
                "adapters": service.adapters(),
                "detection": service.detect(host),
            },
            as_json,
        )


@tools_app.command("approve")
def tools_approve(
    plan_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().approve(plan_id, reason=reason), as_json)


@tools_app.command("integrate")
def tools_integrate(
    host: str = typer.Argument(...),
    scope: str = typer.Option("project", "--scope", help="project|user"),
    target: str = typer.Option(".", "--target", help="target project root"),
    skills_root: str = typer.Option("", "--skills-root"),
    approval_id: str = typer.Option("", "--approval-id"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Integrate AES into a host. Dry-run shows the plan; real install needs approval."""
    with _errors():
        service = _integration_service()
        from aes_core.resources import skills_root as resolver_skills_root

        canonical_root = Path(skills_root) if skills_root else resolver_skills_root()
        if dry_run:
            plan = service.plan(
                host=host,
                scope=scope,
                target_root=Path(target),
                canonical_root=canonical_root,
            )
            _emit({"plan": plan.to_dict(), "approval_required": True}, as_json)
            return
        if not approval_id:
            typer.echo(
                "integration requires explicit approval: run `aes tools integrate <host> "
                "--dry-run` to review, then `aes tools approve <plan-id> --reason ...` and "
                "pass --approval-id",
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
            plan_id=approval["plan_id"],
        )
        _emit(result, as_json)


@tools_app.command("verify")
def tools_verify(
    host: str = typer.Argument(...),
    scope: str = typer.Option("project", "--scope"),
    real_host: bool = typer.Option(False, "--real-host"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().verify(host=host, scope=scope, real_host=real_host), as_json)


@tools_app.command("repair")
def tools_repair(
    host: str = typer.Argument(...),
    scope: str = typer.Option("project", "--scope"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().repair(host=host, scope=scope), as_json)


@tools_app.command("upgrade")
def tools_upgrade(
    host: str = typer.Argument(...),
    scope: str = typer.Option("project", "--scope"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_integration_service().upgrade(host=host, scope=scope), as_json)


@tools_app.command("uninstall")
def tools_uninstall(
    host: str = typer.Argument(...),
    scope: str = typer.Option("project", "--scope"),
    approved: bool = typer.Option(False, "--approved"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            _integration_service().uninstall(host=host, scope=scope, approved=approved, dry_run=dry_run),
            as_json,
        )


# ------------------------------------------------------------ aes adapters


@adapters_app.command("list")
def adapters_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(
            {
                "adapters": [
                    {
                        "adapter_id": adapter.spec.adapter_id,
                        "version": adapter.spec.version,
                        "host_product": adapter.spec.host_product,
                        "supported_surfaces": adapter.spec.supported_surfaces,
                        "capabilities": adapter.capability_mapping(),
                    }
                    for adapter in ADAPTERS.values()
                ]
            },
            as_json,
        )


@adapters_app.command("inspect")
def adapters_inspect(
    adapter_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        adapter = ADAPTERS.get(adapter_id)
        if adapter is None:
            typer.echo(f"unknown adapter {adapter_id!r}", err=True)
            raise typer.Exit(3)
        _emit(adapter.spec.to_dict(), as_json)


@adapters_app.command("validate")
def adapters_validate(
    adapter_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        adapter = ADAPTERS.get(adapter_id)
        if adapter is None:
            typer.echo(f"unknown adapter {adapter_id!r}", err=True)
            raise typer.Exit(3)
        errors = []
        spec = adapter.spec
        if not spec.supported_surfaces:
            errors.append("no supported surfaces")
        if not spec.capabilities:
            errors.append("no capability mapping")
        if "UNKNOWN" in [v for v in spec.capabilities.values()] and adapter_id not in (
            "generic-agent-skills",
            "agents-md",
            "mcp-only",
            "cli-only",
        ):
            errors.append("declared capabilities contain UNKNOWN for a known host")
        _emit({"adapter_id": adapter_id, "valid": not errors, "errors": errors}, as_json)


@adapters_app.command("build")
def adapters_build(
    adapter_id: str = typer.Argument(...),
    canonical_root: str = typer.Option("", "--canonical-root"),
    output_root: str = typer.Option("", "--output-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        if adapter_id not in ADAPTERS:
            typer.echo(f"unknown adapter {adapter_id!r}", err=True)
            raise typer.Exit(3)
        from aes_core.resources import repo_root_dev, skills_root

        canonical = Path(canonical_root) if canonical_root else skills_root()
        output = Path(output_root) if output_root else repo_root_dev() / "adapters" / "dist"
        compiler = HostArtifactCompiler(output_root=output)
        skill_dirs = sorted(
            skill_md.parent for skill_md in canonical.rglob("SKILL.md")
        )
        artifacts = []
        for skill_dir in skill_dirs:
            artifact = compiler.compile_skill(
                adapter_id=adapter_id,
                skill_dir=skill_dir,
                canonical_skill_release="S10-RELEASE",
            )
            artifacts.append(
                {
                    "skill": parse_skill_dir(skill_dir).name,
                    "host_artifact_id": artifact.host_artifact_id,
                    "artifact_hash": artifact.artifact_hash,
                    "generated_files": artifact.generated_files,
                }
            )
        _emit({"adapter_id": adapter_id, "built": len(artifacts), "artifacts": artifacts}, as_json)


@adapters_app.command("test")
def adapters_test(
    adapter_id: str = typer.Argument(...),
    canonical_root: str = typer.Option("", "--canonical-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """ADAPTER_FIXTURE eval: deterministic build reproducibility."""
    with _errors():
        if adapter_id not in ADAPTERS:
            typer.echo(f"unknown adapter {adapter_id!r}", err=True)
            raise typer.Exit(3)
        from aes_core.resources import skills_root

        canonical = Path(canonical_root) if canonical_root else skills_root()
        import tempfile

        first: dict[str, str] = {}
        with tempfile.TemporaryDirectory(prefix="aes-adapter-test-") as tmp:
            output = Path(tmp) / "out"
            compiler = HostArtifactCompiler(output_root=output)
            for skill_dir in sorted(skill_md.parent for skill_md in canonical.rglob("SKILL.md")):
                artifact = compiler.compile_skill(
                    adapter_id=adapter_id,
                    skill_dir=skill_dir,
                    canonical_skill_release="S10-RELEASE",
                )
                first[parse_skill_dir(skill_dir).name] = artifact.artifact_hash
            second_output = Path(tmp) / "out2"
            compiler2 = HostArtifactCompiler(output_root=second_output)
            reproducible = True
            for skill_dir in sorted(skill_md.parent for skill_md in canonical.rglob("SKILL.md")):
                artifact = compiler2.compile_skill(
                    adapter_id=adapter_id,
                    skill_dir=skill_dir,
                    canonical_skill_release="S10-RELEASE",
                )
                if first[parse_skill_dir(skill_dir).name] != artifact.artifact_hash:
                    reproducible = False
        _emit(
            {
                "eval_type": "ADAPTER_FIXTURE",
                "adapter_id": adapter_id,
                "reproducible": reproducible,
                "skills": len(first),
                "result": "PASSED" if reproducible else "FAILED",
            },
            as_json,
        )


@adapters_app.command("compatibility")
def adapters_compatibility(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        matrix = {
            adapter_id: adapter.capability_mapping()
            for adapter_id, adapter in sorted(ADAPTERS.items())
        }
        _emit({"capability_matrix": matrix}, as_json)

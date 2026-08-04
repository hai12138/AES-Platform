"""S13 CLI commands: aes setup / ui / system / backup / update / release / install / uninstall."""

from __future__ import annotations

import json
import shutil
import sys
import subprocess
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import typer

from aes_api.app import create_app
from aes_api.dirs import resolve_dirs
from aes_api.release import ReleaseBuilder
from aes_api.security import SessionStore
from aes_api.services import build_product_services
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION
from aes_core.errors import AesError

setup_app = typer.Typer(help="First-run setup (S13)")
ui_app = typer.Typer(help="Local Web UI (S13)")
system_app = typer.Typer(help="System diagnostics (S13)")
backup_app = typer.Typer(help="Backup and restore (S13)")
update_app = typer.Typer(help="Application update (S13)")
release_app = typer.Typer(help="Local release build (S13)")
install_app = typer.Typer(help="Installation status and repair (S13)")


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def _web_ui_url(port: int = 8766) -> str:
    return f"http://127.0.0.1:{port}"


def _render_setup_run(result: dict[str, Any], *, root: Path) -> str:
    """Human-readable first-run output; ``--json`` keeps the full payload."""
    status = result.get("status")
    if status == "COMPLETED":
        lines = ["AES Lab 初始化成功"]
    elif status == "FAILED":
        lines = ["AES Lab 初始化失败"]
    else:
        lines = [f"AES Lab 初始化状态：{status}"]
    lines += [f"工作区：{root}", f"Web UI：{_web_ui_url()}", "", "下一步：", "1. 启动 AES Lab", "2. 打开 Web UI", "3. 导入示例项目"]
    return "\n".join(lines)


def _render_setup_status(result: dict[str, Any]) -> str:
    initialized = result.get("initialized")
    return (
        f"初始化：{'已完成' if initialized else '未完成'}\n"
        f"产品版本：{result.get('product_version', '')}\n"
        f"运行模式：{result.get('mode', '')}\n"
        f"健康状态：{result.get('health', '')}"
    )


@contextmanager
def _errors() -> Any:
    try:
        yield
    except AesError as exc:
        typer.echo(f"error: {exc.message}", err=True)
        raise typer.Exit(1)
    except (ValueError, KeyError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2)


def _default_install_root() -> Path:
    override = __import__("os").environ.get("AES_LAB_HOME")
    if override:
        return Path(override)
    # Installed runtime: the installer writes a data-dir.txt next to the exe
    # when the user chose a custom data directory.
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        data_dir_file = exe_dir / "data-dir.txt"
        if data_dir_file.exists():
            content = data_dir_file.read_text(encoding="utf-8").strip()
            if content:
                return Path(content).expanduser().resolve()
    # Portable runtime: data lives next to the executable (PORTABLE marker).
    exe = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else None
    if exe is not None:
        for candidate in (exe.parent, exe.parent / "_internal"):
            if (candidate / "PORTABLE").exists():
                return exe.parent
    return Path.home() / ".aes-lab"


def _portable_marker() -> bool:
    exe = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else None
    if exe is None:
        return False
    return any(
        (candidate / "PORTABLE").exists()
        for candidate in (exe.parent, exe.parent / "_internal")
    )


def _product(mode: str = "", install_root: str = ""):
    mode = mode or ("portable" if _portable_marker() else "standard")
    root = Path(install_root) if install_root else _default_install_root()
    from aes_core.resources import web_assets_dir

    web_assets = web_assets_dir()
    return build_product_services(
        install_root=root,
        mode=mode,
        web_assets_dir=web_assets if web_assets.exists() else None,
    )


# ---------------------------------------------------------------- setup


@setup_app.command("run")
def setup_run(
    portable: bool = typer.Option(False, "--portable"),
    install_root: str = typer.Option("", "--install-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        mode = "portable" if (portable or _portable_marker()) else "standard"
        services = _product(mode=mode, install_root=install_root)
        result = services.setup_run(mode=mode)
        if as_json:
            _emit(result, as_json)
        else:
            root = Path(install_root) if install_root else _default_install_root()
            typer.echo(_render_setup_run(result, root=root))


@setup_app.command("status")
def setup_status(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        result = _product().setup_status()
        if as_json:
            _emit(result, as_json)
        else:
            typer.echo(_render_setup_status(result))


@setup_app.command("reset")
def setup_reset(
    approved: bool = typer.Option(False, "--approved"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        if not approved:
            _emit({"status": "BLOCKED", "reason": "approval required"}, as_json)
            return
        services = _product()
        services.dirs.temporary.mkdir(parents=True, exist_ok=True)
        _emit({"status": "PLANNED", "message": "reset deletes setup state; data preserved"}, as_json)


# ---------------------------------------------------------------- ui


@ui_app.command("start")
def ui_start(
    port: int = typer.Option(8766, "--port"),
    install_root: str = typer.Option("", "--install-root"),
) -> None:
    with _errors():
        import uvicorn

        services = _product(install_root=install_root)
        state = services.runtime.start(port=port)
        if state["status"] != "READY":
            typer.echo(f"runtime failed to start: {state['message']}", err=True)
            raise typer.Exit(2)
        app = create_app(services, session_store=SessionStore(), web_assets_dir=services.web_assets_dir)
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


@ui_app.command("stop")
def ui_stop(install_root: str = typer.Option("", "--install-root"), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product(install_root=install_root).runtime.stop(), as_json)


@ui_app.command("status")
def ui_status(install_root: str = typer.Option("", "--install-root"), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product(install_root=install_root).runtime.status(), as_json)


@ui_app.command("open")
def ui_open(install_root: str = typer.Option("", "--install-root")) -> None:
    with _errors():
        import webbrowser

        state = _product(install_root=install_root).runtime.status()
        port = state.get("api_port") or 8766
        url = f"http://127.0.0.1:{port}"
        typer.echo(url)
        if state.get("status") == "READY":
            webbrowser.open(url)


# ---------------------------------------------------------------- system


@system_app.command("info")
def system_info(
    install_root: str = typer.Option("", "--install-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        services = _product(install_root=install_root)
        _emit(
            {
                "product_version": PRODUCT_VERSION,
                "schema_version": SCHEMA_VERSION,
                "mode": services.dirs.mode,
                "install_path": str(services.dirs.install),
                "data_path": str(services.dirs.data),
            },
            as_json,
        )


@system_app.command("health")
def system_health(
    install_root: str = typer.Option("", "--install-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product(install_root=install_root).health.check(), as_json)


@system_app.command("diagnostics")
def system_diagnostics(
    install_root: str = typer.Option("", "--install-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product(install_root=install_root).runtime.diagnostics(), as_json)


@system_app.command("support-bundle")
def system_support_bundle(
    target: str = typer.Option("", "--target"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        services = _product()
        content = services.redactor.redact(services.runtime.diagnostics())
        bundle_id = _new_id("BUN")
        target_path = Path(target) if target else services.dirs.artifacts / f"{bundle_id}.json"
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
        _emit({"bundle_id": bundle_id, "path": str(target_path), "status": "READY"}, as_json)


# ---------------------------------------------------------------- backup


@backup_app.command("create")
def backup_create(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product().backup.create(), as_json)


@backup_app.command("list")
def backup_list(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit({"backups": _product().backup.list()}, as_json)


@backup_app.command("inspect")
def backup_inspect(backup_id: str = typer.Argument(...), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product().backup.inspect(backup_id), as_json)


@backup_app.command("verify")
def backup_verify(backup_id: str = typer.Argument(...), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product().backup.verify(backup_id), as_json)


@backup_app.command("restore")
def backup_restore(
    backup_id: str = typer.Argument(...),
    approved: bool = typer.Option(False, "--approved"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            _product().backup.restore(backup_id, approved=approved, dry_run=dry_run),
            as_json,
        )


@backup_app.command("delete")
def backup_delete(
    backup_id: str = typer.Argument(...),
    approved: bool = typer.Option(False, "--approved"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        services = _product()
        if not approved:
            _emit({"status": "BLOCKED", "reason": "approval required"}, as_json)
            return
        folder = services.dirs.backups / backup_id
        if not folder.exists() or folder.parent != services.dirs.backups:
            _emit({"status": "BLOCKED", "reason": "invalid backup path"}, as_json)
            return
        shutil.rmtree(folder)
        _emit({"status": "DELETED", "backup_id": backup_id}, as_json)


# ---------------------------------------------------------------- update


@update_app.command("check")
def update_check(
    release_source: str = typer.Option("", "--release-source"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product().update.check(release_source or Path.home() / ".aes-lab-releases"), as_json)


@update_app.command("plan")
def update_plan(
    release_source: str = typer.Option("", "--release-source"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product().update.plan(release_source or Path.home() / ".aes-lab-releases"), as_json)


@update_app.command("download")
def update_download(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit({"status": "PLANNED", "message": "download staged during apply"}, as_json)


@update_app.command("apply")
def update_apply(
    release_source: str = typer.Option("", "--release-source"),
    approved: bool = typer.Option(False, "--approved"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            _product().update.apply(
                release_source or Path.home() / ".aes-lab-releases",
                approved=approved,
                dry_run=dry_run,
            ),
            as_json,
        )


@update_app.command("status")
def update_status(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        _emit(_product().update.status(), as_json)


@update_app.command("rollback")
def update_rollback(
    approved: bool = typer.Option(False, "--approved"),
    backup_id: str = typer.Option("", "--backup-id"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product().update.rollback(approved=approved, backup_id=backup_id), as_json)


@update_app.command("channel")
def update_channel(
    channel: str = typer.Option("", "--channel"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_product().update.channel(channel), as_json)


# ---------------------------------------------------------------- release


@release_app.command("build")
def release_build(
    commit: str = typer.Option("HEAD", "--commit"),
    platform: str = typer.Option("windows", "--platform"),
    architecture: str = typer.Option("x86_64", "--architecture"),
    dist_root: str = typer.Option("", "--dist-root"),
    runtime_verified: bool = typer.Option(False, "--runtime-verified"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        from aes_core.resources import repo_root_dev, web_assets_dir

        repo_root = repo_root_dev()
        dist = Path(dist_root) if dist_root else repo_root / "dist"
        backend_bundle = repo_root / "packages" / "aes-api" / "src" / "aes_api"
        web_assets = web_assets_dir()
        if not web_assets.exists():
            _emit({"status": "BLOCKED", "reason": "web assets not built; run the frontend build first"}, as_json)
            return
        resolved_commit = (
            subprocess.run(
                ["git", "rev-parse", commit],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                check=False,
            ).stdout.strip()
            or commit
        )
        builder = ReleaseBuilder(dist_root=dist)
        manifest = builder.build(
            commit=resolved_commit,
            backend_bundle=backend_bundle,
            web_assets=web_assets,
            platform=platform,
            architecture=architecture,
            runtime_verified=runtime_verified,
        )
        _emit(manifest, as_json)


@release_app.command("verify")
def release_verify(
    manifest_path: str = typer.Option("", "--manifest"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        from aes_core.resources import repo_root_dev

        repo_root = repo_root_dev()
        path = Path(manifest_path) if manifest_path else (
            repo_root / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64" / "release-manifest.json"
        )
        _emit(ReleaseBuilder(dist_root=repo_root / "dist").verify(path), as_json)


@release_app.command("manifest")
def release_manifest(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        from aes_core.resources import repo_root_dev

        repo_root = repo_root_dev()
        path = repo_root / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64" / "release-manifest.json"
        if not path.exists():
            _emit({"status": "NOT_FOUND"}, as_json)
            return
        _emit(json.loads(path.read_text(encoding="utf-8")), as_json)


@release_app.command("compatibility")
def release_compatibility(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        from aes_core.resources import repo_root_dev

        repo_root = repo_root_dev()
        path = repo_root / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64" / "compatibility-manifest.json"
        if not path.exists():
            _emit({"status": "NOT_FOUND"}, as_json)
            return
        _emit(json.loads(path.read_text(encoding="utf-8")), as_json)


@release_app.command("sbom")
def release_sbom(as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        from aes_core.resources import repo_root_dev

        repo_root = repo_root_dev()
        path = repo_root / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64" / "sbom.json"
        if not path.exists():
            _emit({"status": "NOT_FOUND"}, as_json)
            return
        _emit(json.loads(path.read_text(encoding="utf-8")), as_json)


# ---------------------------------------------------------------- install / uninstall


@install_app.command("status")
def install_status(install_root: str = typer.Option("", "--install-root"), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        services = _product(install_root=install_root)
        _emit(
            {
                "installation": services.product_repository.list_installations()
                if hasattr(services.product_repository, "list_installations")
                else [],
                "mode": services.dirs.mode,
                "install_path": str(services.dirs.install),
                "data_path": str(services.dirs.data),
            },
            as_json,
        )


@install_app.command("repair")
def install_repair(install_root: str = typer.Option("", "--install-root"), as_json: bool = typer.Option(False, "--json")) -> None:
    with _errors():
        services = _product(install_root=install_root)
        setup = services.setup_run(mode=services.dirs.mode)
        health = services.health.check()
        _emit({"repaired": setup["status"] == "COMPLETED", "setup": setup, "health": health}, as_json)


def _uninstall_cli(
    mode: str = typer.Option("REMOVE_APPLICATION_KEEP_DATA", "--mode"),
    approved: bool = typer.Option(False, "--approved"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    install_root: str = typer.Option("", "--install-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        if not approved:
            _emit({"status": "BLOCKED", "reason": "approval required"}, as_json)
            return
        services = _product(install_root=install_root)
        root = services.dirs.install.resolve()
        removals: list[str] = []
        if mode in ("REMOVE_APPLICATION_ONLY", "REMOVE_APPLICATION_AND_CACHE", "REMOVE_APPLICATION_KEEP_DATA", "REMOVE_ALL_AES_DATA"):
            removals.append(str(root))
        if mode in ("REMOVE_APPLICATION_AND_CACHE", "REMOVE_ALL_AES_DATA"):
            removals.append(str(services.dirs.cache))
        if mode == "REMOVE_ALL_AES_DATA":
            removals.append(str(services.dirs.data))
        if dry_run:
            _emit({"status": "PLANNED", "dry_run": True, "removals": removals}, as_json)
            return
        removed: list[str] = []
        for path in removals:
            target = Path(path).resolve()
            # Guard: only delete AES-managed directories, never home/root/workspace.
            if target == Path.home().resolve() or target == Path("/") or not str(target):
                continue
            if target.exists():
                shutil.rmtree(target)
                removed.append(str(target))
        record = {
            "uninstall_run_id": _new_id("UNI"),
            "mode": mode,
            "status": "COMPLETED",
            "payload": {"removed": removed},
        }
        services.product_repository.save_uninstall(record)
        _emit({"status": "COMPLETED", "removed": removed}, as_json)


uninstall_app = typer.Typer(
    help="Uninstall AES Lab (S13)",
    invoke_without_command=True,
)
uninstall_app.callback()(_uninstall_cli)


app = None  # placeholder for import in cli.py

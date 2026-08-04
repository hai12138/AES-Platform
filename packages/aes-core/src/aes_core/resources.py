"""Runtime Resource Resolver (Stable Release Hardening).

All product resources (canonical skills, web assets, project templates,
workflows, fixtures, licenses/notices) must be resolved through this module
instead of source-tree-relative ``Path(__file__).parents[n]`` chains.

Resolution priority:

1. ``AES_LAB_RESOURCE_ROOT`` environment override (portable / fixture use);
2. packaged bundle root (PyInstaller onedir: ``sys._MEIPASS``), where runtime
   resources live under ``<bundle>/resources``;
3. development repository root (resources live at the repository root).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

RESOURCE_ROOT_ENV = "AES_LAB_RESOURCE_ROOT"
# Optional override that points directly at the directory holding the built
# web assets (index.html). Used by tests and by portable deployments that keep
# web assets outside the frozen bundle.
WEB_ASSETS_ENV = "AES_LAB_WEB_ASSETS_DIR"
_RESOURCE_DIR_NAME = "resources"


def packaged_mode() -> bool:
    """True when running from a frozen (PyInstaller) runtime."""
    return bool(getattr(sys, "frozen", False)) or bool(getattr(sys, "_MEIPASS", False))


def bundle_root() -> Path:
    """Directory of the frozen bundle (dev checkout returns the repo root)."""
    if packaged_mode():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)).resolve()
    return repo_root_dev()


def repo_root_dev() -> Path:
    """Development repository root; unused by the packaged runtime."""
    # packages/aes-core/src/aes_core/resources.py -> parents[4] == repo root
    return Path(__file__).resolve().parents[4]


def resources_root() -> Path:
    """Top-level directory that holds runtime resources.

    In a packaged runtime this is ``<bundle>/resources``; in a dev checkout it
    is the repository root (where ``skills/``, ``web/dist``, ``templates/``
    and ``registry/`` live).
    """
    override = os.environ.get(RESOURCE_ROOT_ENV)
    if override:
        return Path(override).expanduser().resolve()
    if packaged_mode():
        return bundle_root() / _RESOURCE_DIR_NAME
    dev = repo_root_dev()
    if (dev / _RESOURCE_DIR_NAME / "skills").exists():
        return dev / _RESOURCE_DIR_NAME
    return dev


def resource_path(*parts: str) -> Path:
    """Resolve a runtime resource by relative path under the resources root."""
    return resources_root().joinpath(*parts)


def skills_root() -> Path:
    """Canonical skills source tree shipped with the product."""
    return resource_path("skills")


def workflows_root() -> Path:
    """Canonical workflow definitions shipped with the product."""
    return resource_path("registry", "workflows")


def templates_root() -> Path:
    """Project templates shipped with the product."""
    return resource_path("templates")


def resolve_web_dist_path() -> Path:
    """Resolve the directory that contains the built web assets (``index.html``).

    Unified resolver covering every deployment shape in one place:

    1. ``AES_LAB_WEB_ASSETS_DIR`` environment override (tests / portable
       deployments that keep web assets outside the bundle);
    2. packaged runtime (PyInstaller onedir / one-file): the bundle root
       (``sys._MEIPASS`` in onedir, executable directory otherwise), checking
       ``resources/web/dist`` and then ``resources/web`` — the PyInstaller spec
       ships the *contents* of ``web/dist`` under ``resources/web``;
    3. development repository: ``web/dist`` (Vite output) and then ``web``.

    The returned path may not exist yet (callers validate ``index.html``).
    """
    override = os.environ.get(WEB_ASSETS_ENV)
    if override:
        return Path(override).expanduser().resolve()
    bundle = bundle_root()
    if packaged_mode():
        candidates = (
            bundle / _RESOURCE_DIR_NAME / "web" / "dist",
            bundle / _RESOURCE_DIR_NAME / "web",
        )
    else:
        # Only the Vite *output* directory is valid built assets; the source
        # web/ (index.html referencing /src/main.tsx) would render a broken
        # page and must not be treated as a built artifact.
        candidates = (
            repo_root_dev() / "web" / "dist",
        )
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    # Last resort: the packaged layout even when the build is incomplete.
    return bundle / _RESOURCE_DIR_NAME / "web"


def web_assets_dir() -> Path:
    """Built web assets (directory containing ``index.html``)."""
    return resolve_web_dist_path()


def fixtures_root() -> Path:
    """Product fixtures shipped with the runtime."""
    packaged = resource_path("fixtures")
    if packaged.is_dir():
        return packaged
    dev = resource_path("tests", "fixtures")
    if dev.is_dir():
        return dev
    return packaged


def license_dir() -> Path:
    """License / third-party notice documents shipped with the product."""
    return resource_path("licenses")


def standards_root() -> Path:
    """Curated standards (profiles, rules, schemas) shipped with the product."""
    return resource_path("standards")

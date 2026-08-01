"""Plugin registry with conflict detection and lifecycle management."""

from __future__ import annotations

from aes_core.errors import ErrorCode, PluginError
from aes_core.plugins.context import PluginContext
from aes_core.plugins.discovery import PluginHandle


class PluginRegistry:
    """Register, activate and deactivate plugins.

    Activation contract: the plugin module may define
    `activate(context: PluginContext) -> None` and `deactivate() -> None`.
    If any activation fails, already-activated plugins are deactivated first
    and PluginError(PLUGIN_ACTIVATION_FAILED) is raised, keeping the registry usable.
    """

    def __init__(self) -> None:
        self._plugins: dict[str, PluginHandle] = {}
        self._active: set[str] = set()

    def register(self, handle: PluginHandle) -> None:
        if handle.name in self._plugins:
            raise PluginError(
                ErrorCode.PLUGIN_CONFLICT,
                f"plugin {handle.name!r} is already registered (version {self._plugins[handle.name].metadata.version})",
            )
        self._plugins[handle.name] = handle

    def register_all(self, handles: list[PluginHandle]) -> None:
        for handle in handles:
            self.register(handle)

    def get(self, name: str) -> PluginHandle:
        try:
            return self._plugins[name]
        except KeyError as exc:
            raise PluginError(ErrorCode.PLUGIN_NOT_FOUND, f"plugin {name!r} is not registered") from exc

    def names(self) -> list[str]:
        return sorted(self._plugins)

    def active(self) -> list[str]:
        return sorted(self._active)

    def activate(self, name: str, context: PluginContext) -> None:
        handle = self.get(name)
        if name in self._active:
            return
        activator = getattr(handle.module, "activate", None)
        try:
            if callable(activator):
                activator(context)
        except Exception as exc:
            self.deactivate_all()
            raise PluginError(
                ErrorCode.PLUGIN_ACTIVATION_FAILED,
                f"activation of plugin {name!r} failed: {exc}",
                details={"plugin": name},
                cause=exc,
            ) from exc
        self._active.add(name)

    def activate_all(self, context: PluginContext) -> list[str]:
        for name in self.names():
            self.activate(name, context)
        return self.active()

    def deactivate(self, name: str) -> None:
        handle = self.get(name)
        deactivator = getattr(handle.module, "deactivate", None)
        if name in self._active and callable(deactivator):
            deactivator()
        self._active.discard(name)

    def deactivate_all(self) -> None:
        for name in list(self._active):
            try:
                self.deactivate(name)
            except Exception:
                self._active.discard(name)

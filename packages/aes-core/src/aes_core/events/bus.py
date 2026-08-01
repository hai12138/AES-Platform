"""Synchronous local event bus with error isolation."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from aes_core.errors import ErrorCode, EventBusError

Handler = Callable[["Event"], Any]


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any] = field(default_factory=dict)
    source: str | None = None
    trace_id: str | None = None
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class EventPublishReport:
    event: Event
    handled: int = 0
    errors: list[tuple[Handler, Exception]] = field(default_factory=list)

    @property
    def failed(self) -> int:
        return len(self.errors)


class EventBus:
    """Thread-safe local event bus.

    A handler exception never breaks other handlers (error isolation); errors are
    collected in the publish report. `publish` never raises for handler failures.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._handlers: list[tuple[str | None, Handler, bool]] = []
        self._closed = False

    def subscribe(self, event_name: str | None = None, *, once: bool = False) -> Callable[[Handler], Handler]:
        """Decorator-style or direct subscription; returns an unsubscribe callable."""

        def register(handler: Handler) -> Handler:
            with self._lock:
                if self._closed:
                    raise EventBusError(ErrorCode.EVENT_BUS_CLOSED, "event bus is closed")
                self._handlers.append((event_name, handler, once))
            return handler

        return register

    def unsubscribe(self, handler: Handler) -> bool:
        with self._lock:
            before = len(self._handlers)
            self._handlers = [item for item in self._handlers if item[1] is not handler]
            return len(self._handlers) < before

    def publish(
        self,
        event: Event | str,
        *,
        payload: dict[str, Any] | None = None,
        source: str | None = None,
        trace_id: str | None = None,
    ) -> EventPublishReport:
        if isinstance(event, str):
            event = Event(name=event, payload=payload or {}, source=source, trace_id=trace_id)
        with self._lock:
            if self._closed:
                raise EventBusError(ErrorCode.EVENT_BUS_CLOSED, "event bus is closed")
            snapshot = list(self._handlers)
        report = EventPublishReport(event=event)
        for event_name, handler, once in snapshot:
            if event_name is not None and event_name != event.name:
                continue
            report.handled += 1
            try:
                handler(event)
            except Exception as exc:  # noqa: BLE001 - isolation boundary
                report.errors.append((handler, exc))
            if once:
                self.unsubscribe(handler)
        return report

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._handlers.clear()

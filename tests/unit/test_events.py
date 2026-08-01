"""Unit tests for the local event bus."""

from __future__ import annotations

import pytest

from aes_core.errors import ErrorCode, EventBusError
from aes_core.events.bus import Event, EventBus


def test_subscribe_and_publish() -> None:
    bus = EventBus()
    received: list[Event] = []

    @bus.subscribe("source.synced")
    def handler(event: Event) -> None:
        received.append(event)

    report = bus.publish("source.synced", payload={"commit": "abc"})
    assert report.handled == 1
    assert report.failed == 0
    assert received[0].name == "source.synced"
    assert received[0].payload == {"commit": "abc"}


def test_wildcard_and_name_filter() -> None:
    bus = EventBus()
    names: list[str] = []
    bus.subscribe()(lambda event: names.append(event.name))
    bus.subscribe("only.this")(lambda event: names.append("filtered:" + event.name))
    bus.publish("other.event")
    assert names == ["other.event"]
    bus.publish("only.this")
    assert names == ["other.event", "only.this", "filtered:only.this"]


def test_once_subscription() -> None:
    bus = EventBus()
    count = 0

    @bus.subscribe("e", once=True)
    def once_handler(_event: Event) -> None:
        nonlocal count
        count += 1

    bus.publish("e")
    bus.publish("e")
    assert count == 1


def test_error_isolation() -> None:
    bus = EventBus()
    order: list[str] = []

    @bus.subscribe("e")
    def failing(_event: Event) -> None:
        order.append("failing")
        raise ValueError("handler bug")

    @bus.subscribe("e")
    def healthy(_event: Event) -> None:
        order.append("healthy")

    report = bus.publish("e")
    assert report.failed == 1
    assert order == ["failing", "healthy"], "other handlers must still run"
    assert isinstance(report.errors[0][1], ValueError)


def test_unsubscribe() -> None:
    bus = EventBus()
    count = 0

    def handler(_event: Event) -> None:
        nonlocal count
        count += 1

    bus.subscribe("e")(handler)
    assert bus.unsubscribe(handler) is True
    bus.publish("e")
    assert count == 0


def test_publish_after_close_raises() -> None:
    bus = EventBus()
    bus.close()
    with pytest.raises(EventBusError) as exc_info:
        bus.publish("e")
    assert exc_info.value.code is ErrorCode.EVENT_BUS_CLOSED

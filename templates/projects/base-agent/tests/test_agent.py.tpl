"""Smoke tests for the AES generated project."""

from src.agent import run


def test_echo() -> None:
    assert run("hello") == "hello"

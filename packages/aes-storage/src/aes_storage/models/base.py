"""Declarative base for AES storage."""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all AES Lab ORM models."""

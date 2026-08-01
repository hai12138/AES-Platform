"""Runtime system configuration table."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base
from aes_storage.models.metadata import utcnow_naive


class SystemConfig(Base):
    __tablename__ = "system_config"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)

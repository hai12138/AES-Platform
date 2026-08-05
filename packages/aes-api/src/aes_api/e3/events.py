"""S13 E3 generic execution event protocol.

Host-specific output must be normalized into these standard events; the raw
host output is stored separately as an artifact and never drives core state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Standard event categories.
CATEGORY_HOST = "HOST"
CATEGORY_MODEL = "MODEL"
CATEGORY_PLAN = "PLAN"
CATEGORY_POLICY = "POLICY"
CATEGORY_FILE = "FILE"
CATEGORY_COMMAND = "COMMAND"
CATEGORY_TEST = "TEST"
CATEGORY_DIFF = "DIFF"
CATEGORY_REVIEW = "REVIEW"
CATEGORY_SYSTEM = "SYSTEM"

ALL_CATEGORIES = (
    CATEGORY_HOST,
    CATEGORY_MODEL,
    CATEGORY_PLAN,
    CATEGORY_POLICY,
    CATEGORY_FILE,
    CATEGORY_COMMAND,
    CATEGORY_TEST,
    CATEGORY_DIFF,
    CATEGORY_REVIEW,
    CATEGORY_SYSTEM,
)


@dataclass
class TaskEvent:
    run_id: str
    event_type: str
    category: str = CATEGORY_SYSTEM
    phase: str = ""
    status: str = ""
    message: str = ""
    source: str = "aes"
    raw_reference: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    sequence: int = 0

"""Model-assisted extraction (optional; degrades without providers)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from jsonschema import Draft202012Validator

from aes_knowledge.extractors.base import Extractor
from aes_knowledge.model import (
    AtomCandidate,
    BlockRef,
    ContextWindow,
    GenerationMethod,
    KnowledgeType,
    SourceRole,
)
from aes_knowledge.version import EXTRACTOR_VERSION, PROMPT_VERSION
from aes_core.errors import ProviderUnavailableError
from aes_core.providers import ExtractionModelProvider

MODEL_CANDIDATE_SCHEMA = {
    "type": "object",
    "required": ["type", "title", "statement"],
    "properties": {
        "type": {"type": "string", "enum": [t.value for t in KnowledgeType]},
        "title": {"type": "string", "minLength": 1},
        "statement": {"type": "string", "minLength": 1},
        "description": {"type": "string"},
        "applies_to": {"type": "array", "items": {"type": "string"}},
        "preconditions": {"type": "array", "items": {"type": "string"}},
        "recommended_actions": {"type": "array", "items": {"type": "string"}},
        "prohibited_actions": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
        "exceptions": {"type": "array", "items": {"type": "string"}},
        "model_name": {"type": "string"},
        "model_version": {"type": "string"},
        "model_confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "additionalProperties": False,
}


class ModelAssistedExtractor(Extractor):
    extractor_id = "model-assisted"
    extractor_version = EXTRACTOR_VERSION
    atom_type = KnowledgeType.CONCEPT  # generic; type comes from provider output

    def __init__(
        self,
        provider: ExtractionModelProvider,
        *,
        max_retries: int = 2,
        prompt_id: str = "aes-knowledge:model-extract",
        prompt_version: str = PROMPT_VERSION,
    ) -> None:
        self.provider = provider
        self.max_retries = max_retries
        self.prompt_id = prompt_id
        self.prompt_version = prompt_version
        self._validator = Draft202012Validator(MODEL_CANDIDATE_SCHEMA)

    def extract(self, context: ContextWindow) -> list[AtomCandidate]:
        blocks = [_block_dict(block) for block in context.window_blocks]
        raw = None
        for attempt in range(self.max_retries + 1):
            try:
                raw = self.provider.extract(blocks, knowledge_type="knowledge_atom")
                break
            except ProviderUnavailableError:
                raise
            except Exception:  # noqa: BLE001 - retry on transient failures
                if attempt >= self.max_retries:
                    raise
        if raw is None:
            return []
        candidates: list[AtomCandidate] = []
        for item in raw:
            if not self._valid(item):
                continue
            response_hash = hashlib.sha256(
                json.dumps(item, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            candidates.append(
                AtomCandidate(
                    atom_type=KnowledgeType(item["type"]),
                    title=str(item["title"]),
                    statement=str(item["statement"]),
                    description=str(item.get("description") or ""),
                    applies_to=_strings(item.get("applies_to")),
                    preconditions=_strings(item.get("preconditions")),
                    recommended_actions=_strings(item.get("recommended_actions")),
                    prohibited_actions=_strings(item.get("prohibited_actions")),
                    limitations=_strings(item.get("limitations")),
                    exceptions=_strings(item.get("exceptions")),
                    source_blocks=[
                        BlockRef(
                            source_block_id=str(context.primary_block["id"]),
                            source_compile_run=str(context.primary_block.get("compile_run_id") or ""),
                            source_snapshot=str(context.primary_block.get("snapshot_id") or ""),
                            source_file=str(context.primary_block.get("file_path") or ""),
                            role=SourceRole.PRIMARY,
                        )
                    ],
                    generation_method=GenerationMethod.MODEL_ASSISTED,
                    extractor_id=self.extractor_id,
                    extractor_version=self.extractor_version,
                    model_provider=self.provider.name,
                    model_name=str(item.get("model_name") or self.provider.name),
                    model_version=str(item.get("model_version") or "unknown"),
                    prompt_id=self.prompt_id,
                    prompt_version=self.prompt_version,
                    confidence=0.0,  # system confidence, never provider self-score
                    meta={
                        "response_hash": response_hash,
                        "model_confidence": item.get("model_confidence"),
                        "provider": self.provider.name,
                    },
                )
            )
        return candidates

    def _valid(self, item: Any) -> bool:
        return self._validator.is_valid(item)


def _block_dict(block: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": block.get("id"),
        "block_type": block.get("block_type"),
        "heading_path": block.get("heading_path") or [],
        "raw_content": (block.get("raw_content") or "")[:8000],
        "normalized_content": (block.get("normalized_content") or "")[:8000],
        "start_line": block.get("start_line"),
        "end_line": block.get("end_line"),
        "meta": block.get("meta") or {},
    }


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]

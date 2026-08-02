"""Model-assisted extraction: validation, retry, degradation."""

from __future__ import annotations

import pytest

from aes_core.errors import ProviderUnavailableError
from aes_knowledge.context import BlockIndex, ContextAssembler
from aes_knowledge.extractors.model import ModelAssistedExtractor
from aes_knowledge.model import GenerationMethod, KnowledgeType
from tests.fixtures.knowledge_helpers import FakeExtractionProvider


def _context():
    block = {
        "id": "b1",
        "document_id": "doc1",
        "compile_run_id": "run1",
        "snapshot_id": "snap1",
        "file_path": "book/ch1.md",
        "block_type": "PARAGRAPH",
        "ordinal": 1,
        "heading_path": ["章"],
        "logical_block_id": "L1",
        "content_hash": "h1",
        "raw_content": "内容",
        "normalized_content": "内容",
        "start_line": 1,
        "end_line": 1,
        "meta": {},
    }
    index = BlockIndex.build([block], [])
    return ContextAssembler().assemble(block, index)


def test_valid_model_output_becomes_candidate() -> None:
    extractor = ModelAssistedExtractor(FakeExtractionProvider())
    candidates = extractor.extract(_context())
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.generation_method is GenerationMethod.MODEL_ASSISTED
    assert candidate.model_provider == "fake-provider"
    assert candidate.prompt_version
    assert candidate.meta.get("response_hash")
    assert candidate.confidence == 0.0  # never provider self-score


def test_provider_unavailable_degrades() -> None:
    extractor = ModelAssistedExtractor(FakeExtractionProvider(mode="unavailable"))
    with pytest.raises(ProviderUnavailableError):
        extractor.extract(_context())


def test_malformed_output_is_rejected() -> None:
    extractor = ModelAssistedExtractor(FakeExtractionProvider(mode="malformed"))
    assert extractor.extract(_context()) == []


def test_retry_on_transient_failure() -> None:
    provider = FakeExtractionProvider(fail_count=1)
    extractor = ModelAssistedExtractor(provider, max_retries=2)
    candidates = extractor.extract(_context())
    assert len(candidates) == 1
    assert provider.calls == 2


def test_retry_exhausted_raises() -> None:
    provider = FakeExtractionProvider(fail_count=10)
    extractor = ModelAssistedExtractor(provider, max_retries=2)
    with pytest.raises(RuntimeError):
        extractor.extract(_context())


def test_model_fields_recorded_and_types_mapped() -> None:
    provider = FakeExtractionProvider(
        output=[
            {
                "type": "Pattern",
                "title": "模式",
                "statement": "模型提取的模式。",
                "model_name": "fake-1",
                "model_version": "2.0",
            }
        ]
    )
    extractor = ModelAssistedExtractor(provider)
    candidates = extractor.extract(_context())
    assert candidates[0].atom_type is KnowledgeType.PATTERN
    assert candidates[0].model_name == "fake-1"
    assert candidates[0].model_version == "2.0"

"""Provider abstraction layer.

Model capabilities are isolated behind these interfaces so the product core
never depends on a concrete model. Providers are optional: when none is
configured, `ProviderRegistry.available()` is False and callers degrade
deterministically.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any

from aes_core.config.runtime import RuntimeConfig
from aes_core.logging.structured import StructuredLogger


class ProviderCapability(str, Enum):
    EMBEDDING = "embedding"
    RERANKER = "reranker"
    EXTRACTION = "extraction"
    SEMANTIC_REVIEW = "semantic_review"


@dataclass
class ProviderContext:
    """Runtime context passed to providers at initialization."""

    config: RuntimeConfig | None = None
    logger: StructuredLogger | None = None
    storage_url: str | None = None


class Provider(ABC):
    capability: ProviderCapability

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def initialize(self, context: ProviderContext) -> None:
        """Prepare the provider; may be a no-op for stateless providers."""

    @abstractmethod
    def close(self) -> None:
        """Release resources; must be idempotent."""

    def is_available(self) -> bool:
        return True


class EmbeddingProvider(Provider):
    capability = ProviderCapability.EMBEDDING

    @abstractmethod
    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        ...

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        ...


class RerankerProvider(Provider):
    capability = ProviderCapability.RERANKER

    @abstractmethod
    def rerank(self, query: str, documents: list[str], *, top_k: int | None = None) -> list[tuple[int, float]]:
        ...


class ExtractionModelProvider(Provider):
    capability = ProviderCapability.EXTRACTION

    @abstractmethod
    def extract(self, blocks: list[dict[str, Any]], *, knowledge_type: str) -> list[dict[str, Any]]:
        """Return candidate knowledge atoms.

        Every returned item MUST include provider/model_version/prompt_version
        so model-generated content can never silently become a standard.
        """


@dataclass(frozen=True)
class SemanticReview:
    """An opinion, never a deterministic verdict."""

    finding_id: str
    opinion: str
    confidence: float
    rationale: str
    provider_name: str
    model_version: str | None = None


class SemanticReviewProvider(Provider):
    capability = ProviderCapability.SEMANTIC_REVIEW

    @abstractmethod
    def review(self, finding: dict[str, Any]) -> SemanticReview:
        ...

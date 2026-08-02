"""S7 hybrid retrieval and retrieval evaluation (aes-knowledge subpackage).

The retrieval subsystem is delivered inside the knowledge domain so the frozen
module-dependency manifest stays untouched.  Domain projections for
experiments/standards are injected from the CLI composition layer through the
``EntityProjector`` protocol.
"""

from aes_knowledge.retrieval.version import (
    CITATION_VERSION,
    CONTEXT_VERSION,
    FUSION_VERSION,
    INDEX_VERSION,
    PROJECTION_VERSION,
    RETRIEVAL_VERSION,
    TOKENIZER_VERSION,
)

__all__ = [
    "RETRIEVAL_VERSION",
    "PROJECTION_VERSION",
    "TOKENIZER_VERSION",
    "FUSION_VERSION",
    "INDEX_VERSION",
    "CITATION_VERSION",
    "CONTEXT_VERSION",
]

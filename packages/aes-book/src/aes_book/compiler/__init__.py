"""Deterministic Book Compiler (S3).

Heavy imports are lazy (PEP 562) so that downstream packages importing
`aes_book.storage.compiler_repository` do not trigger a circular import through
`aes_book.compiler.compiler`.
"""

from aes_book.compiler.model import (
    AnnotationType,
    BlockAnnotation,
    BlockEdge,
    BlockType,
    CompileDiagnostic,
    CompileStatus,
    DiagnosticLevel,
    DocumentStatus,
    EdgeType,
    FileClass,
    MatchKind,
    SourceBlock,
    SourceDocument,
    SourceResource,
)

__all__ = [
    "FileClass",
    "BlockType",
    "CompileStatus",
    "DiagnosticLevel",
    "DocumentStatus",
    "EdgeType",
    "AnnotationType",
    "MatchKind",
    "SourceDocument",
    "SourceBlock",
    "BlockEdge",
    "BlockAnnotation",
    "SourceResource",
    "CompileDiagnostic",
]


def __getattr__(name: str):
    if name in ("BookCompiler", "CompileLimits", "CompileResult", "COMPILER_VERSION"):
        from aes_book.compiler.compiler import (
            COMPILER_VERSION,
            BookCompiler,
            CompileLimits,
            CompileResult,
        )

        exports = {
            "BookCompiler": BookCompiler,
            "CompileLimits": CompileLimits,
            "CompileResult": CompileResult,
            "COMPILER_VERSION": COMPILER_VERSION,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

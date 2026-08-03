"""Deterministic retrieval stub (AES rag-agent template)."""


def retrieve(query: str, sources: dict[str, str]) -> list[str]:
    return [content for key, content in sources.items() if query.lower() in key.lower()]

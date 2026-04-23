"""Knowledge manager for loading PDFs and other documents as agent knowledge."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from crewai.knowledge import Knowledge
from crewai.knowledge.source.pdf_knowledge_source import PDFKnowledgeSource


class KnowledgeManager:
    """Manages knowledge sources for CrewDBG agents.

    Handles PDF loading, caching, and provides knowledge sources
    that can be attached to agents for contextual analysis.
    """

    def __init__(
        self,
        storage_path: str = "./knowledge_db",
        chunk_size: int = 4000,
        chunk_overlap: int = 200,
        embedder: dict[str, Any] | None = None,
    ):
        self.storage_path = storage_path
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.embedder = embedder or {
            "provider": "openai",
            "config": {"model": "text-embedding-3-small"},
        }
        self._knowledge_cache: dict[str, Knowledge] = {}

    def _collection_key(self, pdf_paths: list[str]) -> str:
        """Generate a stable cache key from a list of PDF paths."""
        sorted_paths = sorted(str(Path(p).resolve()) for p in pdf_paths)
        content = "|".join(sorted_paths)
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def load_pdf_knowledge(
        self,
        pdf_paths: list[str],
        collection_name: str | None = None,
    ) -> Knowledge:
        """Load PDFs into a Knowledge instance with vector storage.

        Args:
            pdf_paths: List of paths to PDF files.
            collection_name: Optional name for the vector store collection.
                If not provided, a hash-based name is generated.

        Returns:
            A Knowledge instance ready for agent use.
        """
        cache_key = collection_name or self._collection_key(pdf_paths)

        if cache_key in self._knowledge_cache:
            return self._knowledge_cache[cache_key]

        sources = []
        for path in pdf_paths:
            source = PDFKnowledgeSource(
                file_paths=[path],
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
            )
            sources.append(source)

        knowledge = Knowledge(
            sources=sources,
            collection_name=cache_key,
            embedder=self.embedder,
        )

        self._knowledge_cache[cache_key] = knowledge
        return knowledge

    def get_pdf_sources(self, pdf_paths: list[str]) -> list[PDFKnowledgeSource]:
        """Get PDFKnowledgeSource instances for attaching to agents.

        Args:
            pdf_paths: List of paths to PDF files.

        Returns:
            List of PDFKnowledgeSource instances.
        """
        sources = []
        for path in pdf_paths:
            source = PDFKnowledgeSource(
                file_paths=[path],
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
            )
            sources.append(source)
        return sources

    def clear_cache(self) -> None:
        """Clear the knowledge cache."""
        self._knowledge_cache.clear()

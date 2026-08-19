"""Load sample_policy.md, split by section, and index into ChromaDB."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from app.config import get_settings
from app.rag.vectorstore import reset_vectorstore, upsert_chunks

logger = logging.getLogger(__name__)

DOCUMENT_TITLE = "OmniCare General Insurance Policy 2026"


def load_policy_text(path: Path | None = None) -> str:
    policy_path = path or get_settings().policy_path
    if not policy_path.exists():
        raise FileNotFoundError(f"Policy document not found at {policy_path}")
    return policy_path.read_text(encoding="utf-8")


def split_policy_sections(markdown: str) -> list[dict[str, str]]:
    """Split the policy into meaningful markdown sections rather than the whole doc."""
    text = markdown.replace("\r\n", "\n").strip()
    if not text:
        return []

    parts = re.split(r"(?=^##\s+)", text, flags=re.MULTILINE)
    chunks: list[dict[str, str]] = []
    for part in parts:
        cleaned = part.strip()
        if not cleaned or cleaned.startswith("# ") and "\n## " not in cleaned:
            # Title-only preamble is skipped; section headers carry the content.
            if cleaned.startswith("# ") and "## " not in cleaned:
                continue
        heading_match = re.match(r"^##\s+(.+)$", cleaned, flags=re.MULTILINE)
        if not heading_match:
            continue
        section = heading_match.group(1).strip()
        body = re.sub(r"^##\s+.+$\n?", "", cleaned, count=1, flags=re.MULTILINE).strip()
        if not body:
            continue
        chunks.append(
            {
                "section": section,
                "content": body,
                "source": f"{DOCUMENT_TITLE} — {section}",
            }
        )
    return chunks


def ingest_policy(path: Path | None = None, reset: bool = True) -> int:
    markdown = load_policy_text(path)
    chunks = split_policy_sections(markdown)
    if not chunks:
        raise ValueError("Policy document did not contain any indexed sections.")
    if reset:
        reset_vectorstore()
    upsert_chunks(chunks)
    logger.info("Ingested %s policy sections", len(chunks))
    return len(chunks)

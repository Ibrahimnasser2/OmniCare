from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SEED_DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def data_dir(tmp_path, monkeypatch) -> Path:
    shutil.copy(SEED_DATA / "sample_policy.md", tmp_path / "sample_policy.md")
    shutil.copy(SEED_DATA / "mock_claims.json", tmp_path / "mock_claims.json")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("CHROMA_DIR", raising=False)

    from app.agent.memory import memory
    from app.config import reset_settings
    from app.llm import reset_chat_model
    from app.rag.vectorstore import reset_vectorstore

    reset_settings()
    reset_chat_model()
    reset_vectorstore()
    memory.clear_all()

    from app.rag.ingestion import ingest_policy

    ingest_policy()
    return tmp_path


@pytest.fixture
def client(data_dir: Path) -> TestClient:
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

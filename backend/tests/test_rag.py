from app.rag.ingestion import ingest_policy, split_policy_sections
from app.rag.retriever import retrieve_policy


def test_policy_splits_into_sections(data_dir):
    markdown = (data_dir / "sample_policy.md").read_text(encoding="utf-8")
    chunks = split_policy_sections(markdown)
    assert len(chunks) == 2
    assert chunks[0]["section"] == "Section 1: Home Water Damage Coverage"
    assert chunks[1]["section"] == "Section 2: Personal Property Protection"


def test_rag_retrieves_water_damage_section(data_dir):
    ingest_policy(path=data_dir / "sample_policy.md")
    results = retrieve_policy("Is water damage caused by a sudden pipe burst covered?")
    assert results
    top = results[0]
    assert "Home Water Damage Coverage" in top.section
    assert "pipe" in top.content.lower()
    assert "OmniCare General Insurance Policy 2026" in top.source


def test_rag_retrieves_personal_property_section(data_dir):
    ingest_policy(path=data_dir / "sample_policy.md")
    results = retrieve_policy("Are electronics and jewelry covered?")
    assert results
    assert any("Personal Property" in chunk.section for chunk in results)


def test_rag_does_not_use_the_whole_document_as_one_chunk(data_dir):
    ingest_policy(path=data_dir / "sample_policy.md")
    results = retrieve_policy("What is the deductible for sudden pipe bursts?")
    assert results
    assert "Section 2" not in results[0].section
    assert "$500" in results[0].content or "500" in results[0].content

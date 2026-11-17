import pytest
from fastapi.testclient import TestClient


@pytest.mark.unit
def test_list_and_load_samples(client: TestClient):
    # 1. List samples
    resp = client.get("/api/notebooks/samples")
    assert resp.status_code == 200
    samples = resp.json()
    assert len(samples) >= 3
    sample_ids = [s["id"] for s in samples]
    assert "biology-dna" in sample_ids
    assert "ai-transformers" in sample_ids
    assert "world-history" in sample_ids

    # 2. Load biology-dna sample
    create_resp = client.post("/api/notebooks/samples/biology-dna")
    assert create_resp.status_code == 201
    nb = create_resp.json()
    assert "Biology" in nb["title"]
    assert nb["source_count"] == 1
    assert nb["note_count"] == 2
    nb_id = nb["id"]

    # 3. Verify sources exist
    src_resp = client.get(f"/api/notebooks/{nb_id}/sources")
    assert src_resp.status_code == 200
    sources = src_resp.json()
    assert len(sources) == 1
    assert "Cellular Respiration" in sources[0]["filename"]

    # 4. Verify notes exist
    notes_resp = client.get(f"/api/notebooks/{nb_id}/notes")
    assert notes_resp.status_code == 200
    notes = notes_resp.json()
    assert len(notes) == 2

    # 5. Verify studio artifacts exist (Study Guide, Flashcards, Quiz)
    art_resp = client.get(f"/api/notebooks/{nb_id}/studio")
    assert art_resp.status_code == 200
    arts = art_resp.json()
    assert len(arts) == 3
    art_types = [a["artifact_type"] for a in arts]
    assert "flashcards" in art_types
    assert "quiz" in art_types
    assert "study_guide" in art_types

    # 6. Verify 404 on invalid sample
    bad_resp = client.post("/api/notebooks/samples/non-existent-sample")
    assert bad_resp.status_code == 404

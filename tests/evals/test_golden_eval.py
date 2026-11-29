from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.database import Base
from core.models import Chunk, Notebook, Source
from core.prompts import GROUNDING_SYSTEM_TEMPLATE_V1
from core.rag import chroma_store as chroma_store_module
from core.rag import embeddings as embeddings_module
from core.rag import retriever as retriever_module
from core.rag.fts5 import FTS5IndexManager
from core.rag.retriever import HybridRetriever
from core.rag.verifier import CitationVerifier
from tests.evals.evaluator import RAGEvaluator
from tests.evals.golden_dataset import GOLDEN_DOCUMENTS, GOLDEN_EVAL_ITEMS
from tests.fake_provider import FakeEmbeddingProvider, FakeLLMProvider


def _create_isolated_golden_session() -> tuple[Session, str]:
    """Creates an isolated in-memory SQLite DB seeded with GOLDEN_DOCUMENTS and FTS5."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()

    notebook = Notebook(title="Golden Eval Notebook")
    session.add(notebook)
    session.flush()

    fts_rows: list[dict[str, str]] = []
    for doc in GOLDEN_DOCUMENTS:
        source = Source(
            id=doc["id"],
            notebook_id=notebook.id,
            filename=doc["title"],
            file_type="txt",
            is_active=True,
        )
        session.add(source)
        session.flush()

        for chk in doc["chunks"]:
            chunk = Chunk(
                id=chk["id"],
                source_id=source.id,
                notebook_id=notebook.id,
                page_number=chk["page"],
                section_title=chk["section"],
                content=chk["content"],
            )
            session.add(chunk)
            fts_rows.append({
                "id": chk["id"],
                "notebook_id": notebook.id,
                "source_id": source.id,
                "content": chk["content"],
            })

    session.commit()
    FTS5IndexManager.init_fts5(session)
    FTS5IndexManager.sync_chunks_batch(session, fts_rows)

    return session, notebook.id


@pytest.fixture
def golden_eval_db(monkeypatch) -> Generator[tuple[Session, str], None, None]:
    """Provides an isolated in-memory DB session with fake embeddings and isolated vector store."""
    fake_embed = FakeEmbeddingProvider()
    monkeypatch.setattr(embeddings_module, "embedding_provider", fake_embed)
    monkeypatch.setattr(retriever_module, "embedding_provider", fake_embed)
    monkeypatch.setattr(chroma_store_module.chroma_store, "query", lambda **_kwargs: [])

    session, notebook_id = _create_isolated_golden_session()
    try:
        yield session, notebook_id
    finally:
        engine = session.get_bind()
        session.close()
        engine.dispose()


@pytest.mark.eval
@pytest.mark.asyncio
async def test_golden_dataset_metrics(golden_eval_db: tuple[Session, str]):
    """
    Evaluates Golden Test Matrix end-to-end using HybridRetriever + CitationVerifier
    against an isolated in-memory DB session with FakeEmbeddingProvider + FakeLLMProvider.
    """
    session, notebook_id = golden_eval_db

    total_precision = 0.0
    total_recall = 0.0
    total_citation_acc = 0.0
    total_groundedness = 0.0
    total_relevance = 0.0
    abstention_correct = 0
    eval_count = len(GOLDEN_EVAL_ITEMS)

    for item in GOLDEN_EVAL_ITEMS:
        retrieval_query = (
            f"{item['context_turn']} {item['query']}"
            if item.get("context_turn")
            else item["query"]
        )

        context_str, citations = HybridRetriever.retrieve(
            query=retrieval_query,
            notebook_id=notebook_id,
            db=session,
            top_k=4,
        )

        assert "=== BEGIN UNTRUSTED REFERENCE PASSAGE [1] ===" in context_str
        assert "=== END REFERENCE PASSAGE [1] ===" in context_str
        assert len(citations) > 0
        for cit in citations:
            assert cit["snippet"].strip()
            assert cit["_content"].strip()

        retrieved_chunk_ids = [c["chunk_id"] for c in citations]

        ret_metrics = RAGEvaluator.evaluate_retrieval(
            retrieved_chunk_ids,
            item["expected_chunk_ids"],
            k=4,
        )
        total_precision += ret_metrics["precision@k"]
        total_recall += ret_metrics["recall@k"]

        system_instruction = GROUNDING_SYSTEM_TEMPLATE_V1.format(context=context_str)
        tokens: list[str] = []
        async for token in FakeLLMProvider.stream_response(
            prompt=item["query"],
            system_instruction=system_instruction,
        ):
            tokens.append(token)
        generated_text = "".join(tokens)

        cit_metrics = RAGEvaluator.evaluate_citation_accuracy(generated_text, citations)
        total_citation_acc += cit_metrics["citation_accuracy"]

        ground_metrics = RAGEvaluator.evaluate_groundedness(generated_text, citations)
        total_groundedness += ground_metrics["groundedness"]

        rel_metrics = RAGEvaluator.evaluate_answer_relevance(
            query=item["query"],
            generated_text=generated_text,
            should_abstain=item["should_abstain"],
            expected_facts=item.get("expected_facts"),
        )
        total_relevance += rel_metrics["answer_relevance"]

        if RAGEvaluator.evaluate_abstention(generated_text, item["should_abstain"]):
            abstention_correct += 1

    avg_precision = total_precision / eval_count
    avg_recall = total_recall / eval_count
    avg_citation_acc = total_citation_acc / eval_count
    avg_groundedness = total_groundedness / eval_count
    avg_relevance = total_relevance / eval_count
    abstention_rate = abstention_correct / eval_count

    assert avg_precision >= 0.45, f"Precision below threshold: {avg_precision}"
    assert avg_recall >= 0.80, f"Recall below threshold: {avg_recall}"
    assert avg_citation_acc >= 0.70, f"Citation accuracy below threshold: {avg_citation_acc}"
    assert abstention_rate >= 0.80, f"Abstention rate below threshold: {abstention_rate}"
    assert 0.0 <= avg_groundedness <= 1.0
    assert 0.0 <= avg_relevance <= 1.0


@pytest.mark.eval
def test_hybrid_retriever_and_verifier_grounding_pipeline(golden_eval_db: tuple[Session, str]):
    """
    Verifies real HybridRetriever citations with CitationVerifier and RAGEvaluator
    across grounded, uncited, abstention, and deduplication cases.
    """
    session, notebook_id = golden_eval_db

    _context, citations = HybridRetriever.retrieve(
        query="How does Reciprocal Rank Fusion merge sparse and dense rankings?",
        notebook_id=notebook_id,
        db=session,
        top_k=4,
    )
    assert len(citations) >= 2

    # Grounded response using real retrieved chunk content and grouped citation [1, 2]
    grounded_text = (
        f"{citations[0]['_content']} [1]. "
        f"Both sparse and dense rankings are combined effectively [1, 2]."
    )
    grounded_eval = RAGEvaluator.evaluate_groundedness(grounded_text, citations)
    assert grounded_eval["overall_status"] in ("verified", "partial")
    assert grounded_eval["groundedness"] >= 0.5

    # Uncited substantive response must NOT be marked verified
    uncited_res = CitationVerifier.verify(
        "Reciprocal Rank Fusion uses constant k=60 without normalization.",
        citations,
    )
    assert uncited_res["overall_status"] == "unverified"
    assert uncited_res["overall_groundedness"] == 0.0

    # Explicit abstention response is verified
    abstain_res = CitationVerifier.verify(
        "The provided sources do not mention the 1994 FIFA World Cup winner.",
        citations,
    )
    assert abstain_res["overall_status"] == "verified"
    assert abstain_res["overall_groundedness"] == 1.0

    # Evaluator abstention false-positive check and retrieval deduplication
    assert RAGEvaluator.evaluate_abstention(
        "Based on the provided sources, RRF merges rankings with k=60 [1].",
        should_abstain=False,
    )
    assert RAGEvaluator.evaluate_abstention(
        "There is no mention of pediatric paracetamol dosage.",
        should_abstain=True,
    )
    dedup_ret = RAGEvaluator.evaluate_retrieval(
        ["chk_gold_rag_02", "chk_gold_rag_02", "chk_gold_rag_01"],
        ["chk_gold_rag_02", "chk_gold_rag_01"],
        k=2,
    )
    assert dedup_ret["precision@k"] == 1.0
    assert dedup_ret["recall@k"] == 1.0

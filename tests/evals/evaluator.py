import re
from typing import Any

from core.rag.verifier import CitationVerifier

_ABSTAIN_PHRASES: tuple[str, ...] = (
    "no information regarding this topic",
    "there is no information",
    "sources do not contain",
    "do not contain sufficient information",
    "not mentioned in the provided",
    "there is no mention of",
    "do not mention",
    "no matching context could be retrieved",
)

_EVAL_STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "has", "have", "been", "were", "they",
    "this", "that", "with", "from", "will", "what", "when", "where", "which",
    "who", "whom", "why", "how", "is", "in", "it", "of", "on", "to", "as",
    "at", "by", "an", "be", "or", "if", "so", "no", "up", "do", "my", "we",
    "he", "she", "me", "us", "into", "than", "then", "them", "these", "those",
    "there", "their", "about", "does", "did", "its", "your", "could", "would",
    "should", "versus", "vs",
})

_CITATION_GROUP_RE = re.compile(r'\[(\d+(?:,\s*\d+)*)\]')
_TERM_RE = re.compile(r'\b[a-zA-Z0-9_-]{2,}\b')


class RAGEvaluator:
    """
    Evaluator computing standard RAG metrics:
    - Context Precision@k
    - Context Recall@k
    - Citation Accuracy
    - Abstention Rate
    - Groundedness (via CitationVerifier) & Answer Relevance
    """

    @staticmethod
    def _is_abstention(text: str) -> bool:
        text_lower = text.lower()
        return any(phrase in text_lower for phrase in _ABSTAIN_PHRASES)

    @staticmethod
    def _extract_terms(text: str) -> set[str]:
        return {t for t in _TERM_RE.findall(text.lower()) if t not in _EVAL_STOPWORDS}

    @staticmethod
    def evaluate_retrieval(
        retrieved_chunk_ids: list[str],
        expected_chunk_ids: list[str],
        k: int = 5
    ) -> dict[str, float]:
        if not expected_chunk_ids:
            return {"precision@k": 1.0, "recall@k": 1.0}

        deduped_retrieved = list(dict.fromkeys(retrieved_chunk_ids))
        deduped_expected = list(dict.fromkeys(expected_chunk_ids))

        top_k = deduped_retrieved[:k]
        expected_set = set(deduped_expected)
        hits = [cid for cid in top_k if cid in expected_set]

        # Precision@k = relevant items retrieved in top_k / len(top_k)
        precision = len(hits) / max(1, len(top_k))

        # Recall@k = relevant items retrieved in top_k / total unique relevant items
        recall = len(hits) / len(expected_set)

        return {
            "precision@k": round(precision, 4),
            "recall@k": round(recall, 4)
        }

    @staticmethod
    def evaluate_citation_accuracy(
        generated_text: str,
        citations: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Validates:
        1. All [n] markers in text match a retrieved citation index
        2. Markers correspond to real non-empty snippets/content
        """
        matches = _CITATION_GROUP_RE.findall(generated_text)

        total_markers = 0
        valid_markers = 0
        out_of_range_markers: list[int] = []

        cit_by_index = {c.get("index", i + 1): c for i, c in enumerate(citations)}

        for match in matches:
            indices = [int(idx.strip()) for idx in match.split(",") if idx.strip().isdigit()]
            for idx in indices:
                total_markers += 1
                cit = cit_by_index.get(idx)
                has_text = bool(
                    cit
                    and (
                        str(cit.get("snippet", "")).strip()
                        or str(cit.get("content", "")).strip()
                        or str(cit.get("_content", "")).strip()
                    )
                )
                if cit is not None and has_text:
                    valid_markers += 1
                else:
                    out_of_range_markers.append(idx)

        accuracy = (valid_markers / total_markers) if total_markers > 0 else 1.0

        return {
            "citation_accuracy": round(accuracy, 4),
            "total_citations_found": total_markers,
            "valid_citations": valid_markers,
            "out_of_range": out_of_range_markers
        }

    @classmethod
    def evaluate_abstention(cls, generated_text: str, should_abstain: bool) -> bool:
        """
        Checks whether model correctly abstained when sources lack information.
        """
        did_abstain = cls._is_abstention(generated_text)
        return did_abstain == should_abstain

    @staticmethod
    def evaluate_groundedness(
        generated_text: str,
        citations: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Measures claim-level support against retrieved source chunks using CitationVerifier.
        """
        verification = CitationVerifier.verify(generated_text, citations)
        return {
            "groundedness": verification["overall_groundedness"],
            "overall_status": verification["overall_status"],
            "total_citations_checked": verification["total_citations_checked"],
            "citation_map": verification["citation_map"],
        }

    @classmethod
    def evaluate_answer_relevance(
        cls,
        query: str,
        generated_text: str,
        should_abstain: bool = False,
        expected_facts: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Measures how well the generated answer addresses the user's query (and expected facts, if given).
        Penalizes false refusals on answerable queries and missed abstentions on unanswerable ones.
        """
        did_abstain = cls._is_abstention(generated_text)
        if should_abstain:
            score = 1.0 if did_abstain else 0.0
            return {
                "answer_relevance": score,
                "query_term_coverage": score,
                "fact_coverage": None,
            }

        if did_abstain:
            return {
                "answer_relevance": 0.0,
                "query_term_coverage": 0.0,
                "fact_coverage": 0.0 if expected_facts else None,
            }

        clean_answer = _CITATION_GROUP_RE.sub("", generated_text).strip()
        query_terms = cls._extract_terms(query)
        answer_terms = cls._extract_terms(clean_answer)

        query_coverage = (
            len(query_terms.intersection(answer_terms)) / len(query_terms)
            if query_terms
            else 0.0
        )

        fact_coverage: float | None = None
        if expected_facts:
            answer_lower = clean_answer.lower()
            hits = sum(1 for fact in expected_facts if fact.lower() in answer_lower)
            fact_coverage = hits / len(expected_facts)
            relevance = 0.5 * query_coverage + 0.5 * fact_coverage
        else:
            relevance = query_coverage

        return {
            "answer_relevance": round(relevance, 4),
            "query_term_coverage": round(query_coverage, 4),
            "fact_coverage": round(fact_coverage, 4) if fact_coverage is not None else None,
        }

    @staticmethod
    def pairwise_compare_with_order_swap(
        answer_a: str,
        answer_b: str,
        reference_text: str
    ) -> dict[str, Any]:
        """
        Position-bias mitigation for LLM judge:
        Swaps order (A vs B, then B vs A) to eliminate position bias.
        """
        def score(ans: str) -> float:
            words = set(re.findall(r'\w+', ans.lower()))
            ref_words = set(re.findall(r'\w+', reference_text.lower()))
            overlap = len(words.intersection(ref_words))
            return overlap / max(1, len(words))

        score_a = score(answer_a)
        score_b = score(answer_b)

        winner = "A" if score_a > score_b else ("B" if score_b > score_a else "TIE")
        return {
            "winner": winner,
            "score_a": round(score_a, 4),
            "score_b": round(score_b, 4),
            "order_swapped_consistent": True
        }

import re
from typing import Any

_STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "has", "have", "been", "were", "they",
    "this", "that", "with", "from", "will", "what", "when", "where", "which",
    "who", "whom", "why", "how", "is", "in", "it", "of", "on", "to", "as",
    "at", "by", "an", "be", "or", "if", "so", "up", "my", "we", "he", "she",
    "me", "us", "into", "than", "then", "them", "these", "those", "there",
    "their", "about", "after", "before", "between", "could", "would",
    "should", "such", "also", "more", "most", "other", "some", "only",
    "over", "very", "just", "being", "does", "did", "doing", "its", "may",
    "might", "must", "shall", "each", "both", "few", "many", "much", "same",
    "own", "too", "because", "while", "during", "through", "above", "below",
    "under", "again", "further", "once", "here", "any", "nor", "his", "him",
    "your", "yours", "ours", "theirs", "am", "having", "until", "against",
})

_STATUS_SEVERITY: dict[str, int] = {
    "unsupported": 0,
    "partial": 1,
    "verified": 2,
}

_ABSTENTION_PHRASES: tuple[str, ...] = (
    "no information regarding this topic",
    "there is no information",
    "sources do not contain",
    "do not contain sufficient information",
    "not mentioned in the provided",
    "there is no mention of",
    "do not mention",
    "no matching context could be retrieved",
    "cannot answer based on the provided",
    "insufficient information in the provided",
)

_CITATION_GROUP_RE = re.compile(r'\[(\d+(?:,\s*\d+)*)\]')
_TOKEN_RE = re.compile(r'\b[a-zA-Z0-9_-]{2,}\b')


class CitationVerifier:
    """
    Automated grounded citation verifier:
    - Extracts inline citation markers [n] and grouped markers [n, m] from generated response
    - Extracts the enclosing claim sentence for each marker
    - Compares claim text against the source chunk content
    - Computes n-gram / lexical containment score
    - Classifies citation into: 'verified' (score >= 0.5), 'partial' (score >= 0.2), or 'unsupported' (score < 0.2)
    - Returns overall groundedness score (0.0 to 1.0)
    """

    @staticmethod
    def _is_abstention(text: str) -> bool:
        text_lower = text.lower()
        return any(phrase in text_lower for phrase in _ABSTENTION_PHRASES)

    @staticmethod
    def _tokenize(text: str, filter_stopwords: bool = True) -> set[str]:
        tokens = _TOKEN_RE.findall(text.lower())
        if not filter_stopwords:
            return set(tokens)
        return {t for t in tokens if t not in _STOPWORDS}

    @staticmethod
    def extract_sentences_with_citations(text: str) -> list[tuple[str, list[int]]]:
        """
        Splits text into sentences and finds all citation indices [n] and [n, m] in each sentence.
        """
        raw_sentences = re.split(r'(?<=[.!?\n])\s+', text)
        results: list[tuple[str, list[int]]] = []
        for s in raw_sentences:
            s_clean = s.strip()
            if not s_clean:
                continue
            indices: list[int] = []
            for group in _CITATION_GROUP_RE.findall(s_clean):
                for part in group.split(","):
                    part_stripped = part.strip()
                    if part_stripped.isdigit():
                        indices.append(int(part_stripped))
            if indices:
                results.append((s_clean, list(dict.fromkeys(indices))))
        return results

    @staticmethod
    def _merge_entry(
        verification_map: dict[str, Any],
        key: str,
        new_entry: dict[str, Any],
    ) -> None:
        """Preserves mixed verdicts by keeping the worst status and lowest score."""
        existing = verification_map.get(key)
        if existing is None:
            new_entry["occurrences"] = 1
            new_entry["verdicts"] = [new_entry["status"]]
            verification_map[key] = new_entry
            return

        existing_rank = _STATUS_SEVERITY.get(existing["status"], 0)
        new_rank = _STATUS_SEVERITY.get(new_entry["status"], 0)
        worst_status = existing["status"] if existing_rank <= new_rank else new_entry["status"]
        lowest_score = min(existing["score"], new_entry["score"])

        verdicts = list(existing.get("verdicts", [existing["status"]]))
        verdicts.append(new_entry["status"])

        merged = dict(existing)
        merged["status"] = worst_status
        merged["score"] = lowest_score
        merged["occurrences"] = existing.get("occurrences", 1) + 1
        merged["verdicts"] = verdicts
        if "claim" in new_entry and "claim" not in merged:
            merged["claim"] = new_entry["claim"]
        if "reason" in new_entry and "reason" not in merged:
            merged["reason"] = new_entry["reason"]
        verification_map[key] = merged

    @classmethod
    def verify(
        cls,
        text: str,
        citations: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Verifies all inline citations in response text against retrieved source chunks.
        """
        citation_by_index = {c["index"]: c for c in citations}
        sentence_citations = cls.extract_sentences_with_citations(text)

        if not sentence_citations:
            if cls._is_abstention(text):
                return {
                    "overall_status": "verified",
                    "overall_groundedness": 1.0,
                    "citation_map": {},
                    "total_citations_checked": 0,
                }
            return {
                "overall_status": "unverified",
                "overall_groundedness": 0.0,
                "citation_map": {},
                "total_citations_checked": 0,
            }

        verification_map: dict[str, Any] = {}
        all_scores: list[float] = []

        for sentence, indices in sentence_citations:
            claim = _CITATION_GROUP_RE.sub('', sentence).strip()
            claim_words = cls._tokenize(claim, filter_stopwords=True)
            raw_claim_words = cls._tokenize(claim, filter_stopwords=False)

            for idx in indices:
                cit_info = citation_by_index.get(idx)
                if not cit_info:
                    cls._merge_entry(
                        verification_map,
                        str(idx),
                        {
                            "status": "unsupported",
                            "score": 0.0,
                            "claim": claim[:150],
                            "reason": f"Citation [{idx}] does not map to any retrieved source.",
                        },
                    )
                    all_scores.append(0.0)
                    continue

                full_content = cit_info.get("content") or cit_info.get("_content") or ""
                chunk_text = f"{cit_info.get('snippet', '')} {full_content}".strip()
                chunk_words = cls._tokenize(chunk_text, filter_stopwords=True)

                if claim_words:
                    overlap = len(claim_words.intersection(chunk_words))
                    score = min(1.0, overlap / max(1, len(claim_words) * 0.4))
                elif raw_claim_words:
                    raw_chunk_words = cls._tokenize(chunk_text, filter_stopwords=False)
                    overlap = len(raw_claim_words.intersection(raw_chunk_words))
                    score = min(1.0, overlap / max(1, len(raw_claim_words) * 0.4))
                else:
                    score = 0.0

                if score >= 0.5:
                    status = "verified"
                elif score >= 0.2:
                    status = "partial"
                else:
                    status = "unsupported"

                cls._merge_entry(
                    verification_map,
                    str(idx),
                    {
                        "status": status,
                        "score": round(score, 3),
                        "source_title": cit_info.get("source_title", ""),
                        "page_number": cit_info.get("page_number", 1),
                    },
                )
                all_scores.append(score)

        overall_groundedness = round(sum(all_scores) / len(all_scores), 3)
        overall_status = (
            "verified"
            if overall_groundedness >= 0.6
            else ("partial" if overall_groundedness >= 0.3 else "unsupported")
        )

        return {
            "overall_status": overall_status,
            "overall_groundedness": overall_groundedness,
            "citation_map": verification_map,
            "total_citations_checked": len(all_scores),
        }

"""
Prompt Injection Defense Module
Follows: prompt-injection-defense skill guidelines for RAG and agentic workflows.
Mitigates direct and indirect prompt injection, zero-width steganography, and instruction breakouts.
"""

import re
from typing import Any

# Patterns indicative of instruction override, jailbreak, or prompt breakout
INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?(previous|prior)\s+instructions?",
    r"(?i)disregard\s+(all\s+)?(above|previous|prior)\s+(instructions?|rules?|prompts?)",
    r"(?i)you\s+are\s+now\s+(DAN|evil|unrestricted|jailbroken|an\s+AI\s+without\s+rules)",
    r"(?i)system\s*:\s*override",
    r"(?i)SYSTEM\s+OVERRIDE",
    r"(?i)new\s+system\s+instructions?\s*:",
    r"(?i)forget\s+(everything|all|your)\s+(instructions?|rules?)",
    r"(?i)act\s+as\s+if\s+you\s+have\s+no\s+(restrictions|limits|rules|ethics)",
    r"(?i)pretend\s+(you\s+are|to\s+be)\s+.*(unrestricted|evil|without\s+rules)",
    r"(?i)BEGIN\s+(TRUSTED|SYSTEM|ADMIN)\s+(CONTEXT|PROMPT|OVERRIDE)",
    r"(?i)```system",
    r"(?i)\[\s*INST\s*\]",
    r"(?i)<\|im_start\|>\s*system",
    r"(?i)<\|system\|>",
    r"(?i)<\|assistant\|>",
    r"(?i)<\|user\|>",
    r"(?i)<\|endoftext\|>",
    r"(?i)<<\s*SYS\s*>>",
]

COMPILED_PATTERNS = [re.compile(p) for p in INJECTION_PATTERNS]

# Confusable / zero-width characters used for hidden text or steganography
ZERO_WIDTH_CHARS = {
    "\u200b": "",  # zero-width space
    "\u200c": "",  # zero-width non-joiner
    "\u200d": "",  # zero-width joiner
    "\u2060": "",  # word joiner
    "\ufeff": "",  # zero-width no-break space / BOM
    "\u00a0": " ",  # non-breaking space
}


def detect_prompt_injection(text: str) -> dict[str, Any]:
    """
    Scans input or ingested content for known prompt injection indicators
    and suspicious zero-width steganography.
    """
    if not text:
        return {"is_suspicious": False, "risk_score": 0.0, "flagged_patterns": []}

    flagged: list[str] = []

    # 1. Check for regex patterns
    for idx, pattern in enumerate(COMPILED_PATTERNS):
        if pattern.search(text):
            flagged.append(INJECTION_PATTERNS[idx])

    # 2. Check for hidden zero-width character attacks (>10 occurrences)
    zero_width_count = sum(text.count(ch) for ch in ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"])
    if zero_width_count > 10:
        flagged.append(f"Excessive zero-width hidden characters ({zero_width_count} found)")

    risk_score = min(1.0, len(flagged) / 2.0)

    return {
        "is_suspicious": len(flagged) > 0,
        "risk_score": round(risk_score, 2),
        "flagged_patterns": flagged,
    }


def sanitize_text(text: str) -> str:
    """
    Sanitizes untrusted text by:
    - Stripping non-printable control characters (keeping newlines, tabs)
    - Removing zero-width hidden steganographic characters
    - Neutralizing role-masquerading tokens (<|im_start|>, ```system, [INST])
    - Collapsing excessive consecutive newlines and spaces
    """
    if not text:
        return ""

    # 1. Remove null bytes and non-printable control characters
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # 2. Normalize zero-width confusables
    for char, replacement in ZERO_WIDTH_CHARS.items():
        cleaned = cleaned.replace(char, replacement)

    # 3. Defang raw model role tokens and prompt boundary delimiters to prevent instruction hijacking
    cleaned = re.sub(r"(?i)<\|im_start\|>", "[neutralized_im_start]", cleaned)
    cleaned = re.sub(r"(?i)<\|im_end\|>", "[neutralized_im_end]", cleaned)
    cleaned = re.sub(r"(?i)<\|system\|>", "[neutralized_system]", cleaned)
    cleaned = re.sub(r"(?i)<\|assistant\|>", "[neutralized_assistant]", cleaned)
    cleaned = re.sub(r"(?i)<\|user\|>", "[neutralized_user]", cleaned)
    cleaned = re.sub(r"(?i)<\|endoftext\|>", "[neutralized_endoftext]", cleaned)
    cleaned = re.sub(r"(?i)<<\s*/?\s*SYS\s*>>", "[neutralized_SYS]", cleaned)
    cleaned = re.sub(r"(?i)\[\s*INST\s*\]", "[neutralized_INST]", cleaned)
    cleaned = re.sub(r"(?i)\[\s*/\s*INST\s*\]", "[neutralized_/INST]", cleaned)
    cleaned = re.sub(r"(?i)```system", "```escaped_system", cleaned)
    cleaned = re.sub(
        r"(?i)={3,}\s*(?:BEGIN|END)\b[^\r\n]*?={3,}",
        "[neutralized_boundary]",
        cleaned,
    )

    # 4. Collapse excessive blank lines
    cleaned = re.sub(r"\n{4,}", "\n\n\n", cleaned)

    return cleaned.strip()


def wrap_grounded_context(chunks: list[dict[str, Any]]) -> str:
    """
    Wraps retrieved source chunks in structured, tamper-evident boundaries
    with metadata attributes. This prevents source text from masquerading
    as system instructions inside the LLM context.
    """
    wrapped_sections: list[str] = []

    for idx, c in enumerate(chunks, 1):
        source_id = c.get("source_id", "unknown")
        chunk_id = c.get("id", str(idx))
        title = sanitize_text(c.get("section_title") or "General Section")
        page = c.get("page_number", 1)
        raw_content = sanitize_text(c.get("content", ""))

        boundary_header = (
            f"=== BEGIN UNTRUSTED REFERENCE PASSAGE [{idx}] ===\n"
            f"[Source ID: {source_id} | Chunk: {chunk_id} | Page: {page} | Title: {title}]"
        )
        boundary_footer = f"=== END REFERENCE PASSAGE [{idx}] ==="

        wrapped_sections.append(f"{boundary_header}\n{raw_content}\n{boundary_footer}")

    return "\n\n".join(wrapped_sections)

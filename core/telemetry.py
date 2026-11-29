import contextvars
import json
import logging
import re
import time
from contextlib import contextmanager
from typing import Any

# Context variable for distributed request tracing
request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="req_system")

_SENSITIVE_KEY_NAMES = (
    r"[A-Za-z0-9_]*?(?:api_key|gemini_api_key|openai_api_key|anthropic_api_key|password|token|secret)"
)
_QUERY_SECRET_RE = re.compile(
    r"([?&](?:key|api_key|gemini_api_key|openai_api_key|anthropic_api_key|token|access_token|secret|password)=)[^&\s\"'<>]+",
    flags=re.IGNORECASE,
)
_BEARER_RE = re.compile(
    r"(\bBearer\s+)[A-Za-z0-9._~+/=-]+",
    flags=re.IGNORECASE,
)
_JSON_SECRET_RE = re.compile(
    rf'("{_SENSITIVE_KEY_NAMES}"\s*:\s*)"(?:[^"\\]|\\.)*"',
    flags=re.IGNORECASE,
)
_ENV_QUOTED_SECRET_RE = re.compile(
    rf"(\b{_SENSITIVE_KEY_NAMES}\s*=\s*)([\"'])(?:\\.|(?!\2).)*\2",
    flags=re.IGNORECASE,
)
_ENV_UNQUOTED_SECRET_RE = re.compile(
    rf"(\b{_SENSITIVE_KEY_NAMES}\s*=\s*)[^\s\"'&,;}}]+",
    flags=re.IGNORECASE,
)


def redact_secrets(text: str) -> str:
    """Scrubs API keys, Bearer tokens, URL query credentials, and KEY=VALUE secrets from text."""
    if not text:
        return text
    text = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", text)
    text = _BEARER_RE.sub(r"\1[REDACTED]", text)
    text = _JSON_SECRET_RE.sub(r'\1"[REDACTED]"', text)
    text = _ENV_QUOTED_SECRET_RE.sub(r"\1\2[REDACTED]\2", text)
    text = _ENV_UNQUOTED_SECRET_RE.sub(r"\1[REDACTED]", text)
    return text


class SecretRedactionFilter(logging.Filter):
    """Logging filter that scrubs credentials from log records before emission."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = redact_secrets(record.msg)
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        except Exception:
            pass
        return True


class StructuredJsonFormatter(logging.Formatter):
    """
    Structured JSON log formatter with secret redaction and request tracing.
    """
    SENSITIVE_KEYS = {"api_key", "gemini_api_key", "openai_api_key", "anthropic_api_key", "password", "token", "secret"}

    def format(self, record: logging.LogRecord) -> str:
        req_id = request_id_ctx.get()
        log_obj: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "request_id": req_id,
            "message": self._redact(record.getMessage()),
        }

        # Include extra attributes attached to record
        if hasattr(record, "stage_timings"):
            log_obj["timings_ms"] = record.stage_timings
        if hasattr(record, "metrics"):
            log_obj["metrics"] = record.metrics
        if record.exc_info:
            log_obj["exception"] = self._redact(self.formatException(record.exc_info))

        # Redact secrets across serialized JSON payload
        return self._redact(json.dumps(log_obj))

    def _redact(self, text: str) -> str:
        return redact_secrets(text)


def _install_filter_on_logger(target_logger: logging.Logger, redaction_filter: logging.Filter) -> None:
    for handler in target_logger.handlers:
        if not any(isinstance(f, SecretRedactionFilter) for f in handler.filters):
            handler.addFilter(redaction_filter)


def setup_telemetry():
    """Configure notebooklm logger with structured JSON formatting and safe secret redaction."""
    redaction_filter = SecretRedactionFilter()
    root_logger = logging.getLogger("notebooklm")
    root_logger.setLevel(logging.INFO)

    # Avoid duplicate handlers on reload
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        handler.addFilter(redaction_filter)
        root_logger.addHandler(handler)
    else:
        _install_filter_on_logger(root_logger, redaction_filter)

    # Safely install redaction filter on existing root/library handlers without disturbing test capture
    for logger_name in ("", "httpx", "uvicorn", "uvicorn.error", "uvicorn.access", "notebooklm_mcp"):
        _install_filter_on_logger(logging.getLogger(logger_name), redaction_filter)

    return root_logger

logger = logging.getLogger("notebooklm")

class StageTimer:
    """
    Context manager and tracker for granular RAG stage timings (ms).
    Stages: embed, dense, sparse, fusion, rerank, prompt_build, llm_ttft, total.
    """
    def __init__(self):
        self.timings: dict[str, float] = {}
        self._start_time: float = time.perf_counter()

    @contextmanager
    def time_stage(self, stage_name: str):
        t0 = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self.timings[stage_name] = elapsed_ms

    def record_stage(self, stage_name: str, duration_ms: float):
        self.timings[stage_name] = round(duration_ms, 2)

    def finish(self) -> dict[str, float]:
        self.timings["total"] = round((time.perf_counter() - self._start_time) * 1000.0, 2)
        return self.timings

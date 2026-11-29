import os
import re
import shutil
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from core.config import settings
from core.ingest.chunker import SemanticChunker
from core.ingest.docx_parser import DocxParser
from core.ingest.md_parser import MarkdownParser
from core.ingest.pdf_parser import PDFParser
from core.models import Chunk, Source
from core.security.injection_defense import sanitize_text
from core.telemetry import logger


def _resolve_storage_path(internal_file_id: str) -> Path:
    """Resolves a storage path under STORAGE_UPLOADS_DIR and enforces strict directory confinement."""
    uploads_root = settings.STORAGE_UPLOADS_DIR.resolve()
    uploads_root.mkdir(parents=True, exist_ok=True)
    dest_path = (uploads_root / internal_file_id).resolve()
    if not dest_path.is_relative_to(uploads_root):
        raise ValueError("Path traversal attempt detected in storage destination.")
    return dest_path


def _sanitize_metadata(value: str | None, fallback: str, max_length: int = 255) -> str:
    """Sanitizes single-line metadata fields (filename, title, section_title) against injection."""
    cleaned = sanitize_text(value or "")
    cleaned = re.sub(r"[\r\n\t]+", " ", cleaned).strip()
    if not cleaned:
        return fallback[:max_length]
    return cleaned[:max_length]


def _cleanup_orphan_file(dest_path: Path) -> None:
    """Removes an orphaned file on disk if ingestion fails prior to commit."""
    if dest_path.exists():
        try:
            dest_path.unlink()
        except OSError as cleanup_err:
            logger.warning(f"Failed to remove orphan upload file '{dest_path}': {cleanup_err}")


def _index_chunks(db: Session, source_id: str, all_chunks: list[Chunk]) -> None:
    """Indexes committed chunks into ChromaDB and SQLite FTS5, logging failures explicitly."""
    if not all_chunks:
        return

    try:
        from core.rag.chroma_store import chroma_store
        from core.rag.embeddings import embedding_provider

        chunk_records = [
            {
                "id": c.id,
                "notebook_id": c.notebook_id,
                "source_id": c.source_id,
                "page_number": c.page_number,
                "section_title": c.section_title or "General",
                "content": c.content,
            }
            for c in all_chunks
        ]
        embeddings = embedding_provider.embed_batch([c["content"] for c in chunk_records])
        chroma_store.add_chunks(chunk_records, embeddings)
    except Exception as exc:
        logger.error(f"ChromaDB indexing failed for source_id={source_id}: {exc}", exc_info=True)

    try:
        from core.rag.fts5 import FTS5IndexManager

        FTS5IndexManager.init_fts5(db)
        FTS5IndexManager.sync_chunks_batch(
            db,
            [
                {
                    "id": c.id,
                    "notebook_id": c.notebook_id,
                    "source_id": c.source_id,
                    "content": c.content,
                }
                for c in all_chunks
            ],
        )
    except Exception as exc:
        logger.error(f"FTS5 indexing failed for source_id={source_id}: {exc}", exc_info=True)
        db.rollback()


class IngestionPipeline:
    @staticmethod
    def process_file(
        notebook_id: str,
        filename: str,
        temp_file_path: Path,
        db: Session
    ) -> Source:
        """
        Ingests an uploaded file, extracts text, chunks it, and saves metadata into DB.
        Stores files strictly under internally generated IDs to prevent path traversal.
        """
        safe_display_filename = _sanitize_metadata(
            os.path.basename((filename or "").replace("\\", "/")),
            fallback="document.txt",
        )
        raw_ext = safe_display_filename.split(".")[-1].lower() if "." in safe_display_filename else "txt"
        safe_ext = raw_ext if raw_ext in ["pdf", "md", "markdown", "txt", "docx", "doc"] else "txt"

        # Save file to permanent uploads directory using internal ID
        internal_file_id = f"src_{uuid.uuid4().hex[:12]}.{safe_ext}"
        dest_path = _resolve_storage_path(internal_file_id)

        try:
            shutil.copyfile(temp_file_path, dest_path)
            file_size = os.path.getsize(dest_path)

            ext = safe_ext

            # Parse sections based on extension
            if ext == "pdf":
                sections = PDFParser.parse(dest_path)
            elif ext in ["md", "markdown", "txt"]:
                sections = MarkdownParser.parse(dest_path)
            elif ext in ["docx", "doc"]:
                sections = DocxParser.parse(dest_path)
            else:
                sections = MarkdownParser.parse(dest_path)

            # Create source record
            source = Source(
                notebook_id=notebook_id,
                filename=safe_display_filename,
                file_type=ext,
                file_size=file_size,
                file_path=str(dest_path),
                parser_version="2.0.0",
                chunker_version="2.0.0",
                is_active=True
            )
            db.add(source)
            db.flush()  # Populates source.id

            # Chunk sections and persist
            total_tokens = 0
            all_chunks: list[Chunk] = []

            for sec in sections:
                sanitized_text = sanitize_text(sec["text"])
                sanitized_section = _sanitize_metadata(sec.get("section"), fallback="General")
                raw_hierarchy = sec.get("heading_hierarchy")
                sanitized_hierarchy = (
                    [_sanitize_metadata(h, fallback="General") for h in raw_hierarchy]
                    if raw_hierarchy
                    else None
                )
                raw_chunks = SemanticChunker.chunk_section(
                    text=sanitized_text,
                    page_number=sec.get("page_number", 1),
                    section_title=sanitized_section,
                    heading_hierarchy=sanitized_hierarchy
                )
                for chk_data in raw_chunks:
                    chunk = Chunk(
                        source_id=source.id,
                        notebook_id=notebook_id,
                        page_number=chk_data["page_number"],
                        section_title=_sanitize_metadata(chk_data.get("section_title"), fallback="General"),
                        content=chk_data["content"],
                        char_start=chk_data["char_start"],
                        char_end=chk_data["char_end"],
                        sha256=chk_data["sha256"]
                    )
                    total_tokens += chk_data["token_count"]
                    all_chunks.append(chunk)

            db.add_all(all_chunks)
            source.token_count = total_tokens
            db.commit()
            db.refresh(source)
        except Exception:
            db.rollback()
            _cleanup_orphan_file(dest_path)
            raise

        _index_chunks(db, source.id, all_chunks)
        return source

    @staticmethod
    def process_pasted_text(
        notebook_id: str,
        title: str,
        content: str,
        db: Session,
        file_type: str = "txt",
    ) -> Source:
        """
        Ingests user-pasted text, web article, or video transcript as a source.
        Stores files strictly under internally generated IDs to prevent path traversal.
        """
        safe_ext = file_type if file_type in ["txt", "md", "web", "youtube"] else "txt"
        clean_title = _sanitize_metadata(title, fallback="Untitled")
        raw_filename = (
            f"{clean_title}.{safe_ext}"
            if not (clean_title.endswith(f".{safe_ext}") or clean_title.endswith(".txt"))
            else clean_title
        )
        filename = _sanitize_metadata(raw_filename, fallback=f"Untitled.{safe_ext}")

        internal_file_id = f"src_{uuid.uuid4().hex[:12]}.{safe_ext}"
        dest_path = _resolve_storage_path(internal_file_id)

        clean_content = sanitize_text(content)
        encoded_bytes = clean_content.encode("utf-8")
        section_title = _sanitize_metadata("Pasted Notes", fallback="Pasted Notes")

        try:
            with open(dest_path, "w", encoding="utf-8") as f:
                f.write(clean_content)

            file_size = len(encoded_bytes)

            source = Source(
                notebook_id=notebook_id,
                filename=filename,
                file_type=safe_ext,
                file_size=file_size,
                file_path=str(dest_path),
                parser_version="2.0.0",
                chunker_version="2.0.0",
                is_active=True
            )
            db.add(source)
            db.flush()

            raw_chunks = SemanticChunker.chunk_section(
                text=clean_content,
                page_number=1,
                section_title=section_title,
                heading_hierarchy=[section_title]
            )

            total_tokens = 0
            all_chunks: list[Chunk] = []
            for chk_data in raw_chunks:
                chunk = Chunk(
                    source_id=source.id,
                    notebook_id=notebook_id,
                    page_number=1,
                    section_title=_sanitize_metadata(chk_data.get("section_title"), fallback=section_title),
                    content=chk_data["content"],
                    char_start=chk_data["char_start"],
                    char_end=chk_data["char_end"],
                    sha256=chk_data["sha256"]
                )
                total_tokens += chk_data["token_count"]
                all_chunks.append(chunk)

            db.add_all(all_chunks)
            source.token_count = total_tokens
            db.commit()
            db.refresh(source)
        except Exception:
            db.rollback()
            _cleanup_orphan_file(dest_path)
            raise

        _index_chunks(db, source.id, all_chunks)
        return source

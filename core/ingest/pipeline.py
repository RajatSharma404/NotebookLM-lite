import os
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
        raw_ext = filename.split(".")[-1].lower() if "." in filename else "txt"
        safe_ext = raw_ext if raw_ext in ["pdf", "md", "markdown", "txt", "docx", "doc"] else "txt"

        # Save file to permanent uploads directory using internal ID
        internal_file_id = f"src_{uuid.uuid4().hex[:12]}.{safe_ext}"
        dest_path = (settings.STORAGE_UPLOADS_DIR / internal_file_id).resolve()
        uploads_root = settings.STORAGE_UPLOADS_DIR.resolve()
        if not str(dest_path).startswith(str(uploads_root)):
            raise ValueError("Path traversal attempt detected in storage destination.")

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
            filename=filename,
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
            raw_chunks = SemanticChunker.chunk_section(
                text=sanitized_text,
                page_number=sec.get("page_number", 1),
                section_title=sec.get("section", "General"),
                heading_hierarchy=sec.get("heading_hierarchy")
            )
            for chk_data in raw_chunks:
                chunk = Chunk(
                    source_id=source.id,
                    notebook_id=notebook_id,
                    page_number=chk_data["page_number"],
                    section_title=chk_data["section_title"],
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

        # Index chunks into ChromaDB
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
                    "content": c.content
                }
                for c in all_chunks
            ]
            embeddings = embedding_provider.embed_batch([c["content"] for c in chunk_records])
            chroma_store.add_chunks(chunk_records, embeddings)
        except Exception:
            pass

        # Index chunks into SQLite FTS5 for sub-10ms sparse lexical retrieval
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
                        "content": c.content
                    }
                    for c in all_chunks
                ]
            )
        except Exception:
            pass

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
        filename = f"{title}.{safe_ext}" if not (title.endswith(f".{safe_ext}") or title.endswith(".txt")) else title
        internal_file_id = f"src_{uuid.uuid4().hex[:12]}.{safe_ext}"
        dest_path = (settings.STORAGE_UPLOADS_DIR / internal_file_id).resolve()
        uploads_root = settings.STORAGE_UPLOADS_DIR.resolve()
        if not str(dest_path).startswith(str(uploads_root)):
            raise ValueError("Path traversal attempt detected in storage destination.")

        clean_content = sanitize_text(content)
        encoded_bytes = clean_content.encode("utf-8")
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
            section_title="Pasted Notes",
            heading_hierarchy=["Pasted Notes"]
        )

        total_tokens = 0
        all_chunks: list[Chunk] = []
        for chk_data in raw_chunks:
            chunk = Chunk(
                source_id=source.id,
                notebook_id=notebook_id,
                page_number=1,
                section_title=chk_data["section_title"],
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
                    "content": c.content
                }
                for c in all_chunks
            ]
            embeddings = embedding_provider.embed_batch([c["content"] for c in chunk_records])
            chroma_store.add_chunks(chunk_records, embeddings)
        except Exception:
            pass

        # Index chunks into SQLite FTS5 for sub-10ms sparse lexical retrieval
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
                        "content": c.content
                    }
                    for c in all_chunks
                ]
            )
        except Exception:
            pass

        return source

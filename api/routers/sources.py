import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.ingest.pipeline import IngestionPipeline
from core.ingest.web_parser import fetch_web_article, fetch_youtube_transcript
from core.models import Chunk, Notebook, Source
from core.schemas import (
    ChunkResponse,
    SourcePasteCreate,
    SourceResponse,
    SourceToggleRequest,
    SourceUrlCreate,
    SourceYouTubeCreate,
)

router = APIRouter(prefix="/notebooks/{notebook_id}/sources", tags=["Sources"])

@router.get("", response_model=list[SourceResponse])
def list_sources(notebook_id: str, db: Session = Depends(get_db)):
    nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")
    return db.query(Source).filter(Source.notebook_id == notebook_id).order_by(Source.created_at.desc()).all()

@router.post("/upload", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def upload_source(
    notebook_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")

    # Validate and sanitize filename to prevent directory traversal
    import re
    raw_filename = file.filename or "uploaded_document.txt"
    safe_filename = os.path.basename(raw_filename).replace("\x00", "")
    safe_filename = re.sub(r'[^\w\s\.\-_()\[\]]', '_', safe_filename).strip()
    if not safe_filename:
        safe_filename = "document.txt"

    suffix = Path(safe_filename).suffix.lower()
    allowed_suffixes = {".pdf", ".md", ".txt", ".markdown", ".docx", ".doc"}
    if suffix not in allowed_suffixes:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{suffix}'. Supported types: PDF, Markdown (.md), Plain Text (.txt), Word (.docx)"
        )

    # Read and validate file content
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File size exceeds 50MB maximum limit.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        source = IngestionPipeline.process_file(
            notebook_id=notebook_id,
            filename=safe_filename,
            temp_file_path=tmp_path,
            db=db
        )
        return source
    finally:
        if tmp_path.exists():
            os.remove(tmp_path)

@router.post("/paste", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
def paste_source(
    notebook_id: str,
    payload: SourcePasteCreate,
    db: Session = Depends(get_db)
):
    nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")

    return IngestionPipeline.process_pasted_text(
        notebook_id=notebook_id,
        title=payload.title,
        content=payload.content,
        db=db,
        file_type="txt",
    )

@router.post("/url", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
def import_url_source(
    notebook_id: str,
    payload: SourceUrlCreate,
    db: Session = Depends(get_db)
):
    nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")

    try:
        title, content = fetch_web_article(str(payload.url), payload.title)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch webpage: {e}")

    return IngestionPipeline.process_pasted_text(
        notebook_id=notebook_id,
        title=title,
        content=content,
        db=db,
        file_type="web",
    )

@router.post("/youtube", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
def import_youtube_source(
    notebook_id: str,
    payload: SourceYouTubeCreate,
    db: Session = Depends(get_db)
):
    nb = db.query(Notebook).filter(Notebook.id == notebook_id).first()
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")

    try:
        title, content = fetch_youtube_transcript(str(payload.url), payload.title)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch YouTube transcript: {e}")

    return IngestionPipeline.process_pasted_text(
        notebook_id=notebook_id,
        title=title,
        content=content,
        db=db,
        file_type="youtube",
    )

@router.patch("/{source_id}", response_model=SourceResponse)
@router.patch("/{source_id}/toggle", response_model=SourceResponse)
def toggle_source(notebook_id: str, source_id: str, payload: SourceToggleRequest, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == source_id, Source.notebook_id == notebook_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    source.is_active = payload.is_active
    db.commit()
    db.refresh(source)
    return source

@router.get("/{source_id}/chunks", response_model=list[ChunkResponse])
def get_source_chunks(notebook_id: str, source_id: str, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == source_id, Source.notebook_id == notebook_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return db.query(Chunk).filter(Chunk.source_id == source_id).order_by(Chunk.page_number.asc(), Chunk.char_start.asc()).all()

@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(notebook_id: str, source_id: str, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == source_id, Source.notebook_id == notebook_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    # Clean up file on disk if exists
    if source.file_path and os.path.exists(source.file_path):
        try:
            os.remove(source.file_path)
        except OSError:
            pass

    # Prune vectors from ChromaDB
    try:
        from core.rag.chroma_store import chroma_store
        chroma_store.delete_source_chunks(source_id)
    except Exception:
        pass

    # Prune full-text entries from SQLite FTS5
    try:
        from core.rag.fts5 import FTS5IndexManager
        FTS5IndexManager.delete_source_chunks(db, source_id)
    except Exception:
        pass

    db.delete(source)
    db.commit()

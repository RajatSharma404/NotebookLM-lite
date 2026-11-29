"""
NotebookLM Model Context Protocol (MCP) Server
Enables IDEs and coding assistants (Claude Desktop, Cursor, Antigravity)
to query, search, and retrieve grounded context from NotebookLM-lite notebooks.
Standard JSON-RPC 2.0 stdio transport.
"""

import json
import logging
import sys
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from core.database import SessionLocal
from core.models import Chunk, Note, Notebook, Source
from core.rag.retriever import HybridRetriever

# Configure logging to stderr so stdout remains clean JSON-RPC protocol messages only
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s [MCP] %(message)s")
logger = logging.getLogger("notebooklm_mcp")

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "notebooklm-mcp-server"
SERVER_VERSION = "1.0.0"

TOOLS_REGISTRY = [
    {
        "name": "list_notebooks",
        "description": "Lists all research notebooks in NotebookLM-lite with source and note counts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "search_notebook",
        "description": "Performs hybrid semantic (dense vector) and lexical (SQLite FTS5 BM25) search over documents in a notebook, returning top ranked grounded passages.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "notebook_id": {"type": "string", "description": "The unique ID of the target notebook"},
                "query": {"type": "string", "description": "The search query or research question"},
                "limit": {"type": "integer", "description": "Maximum number of chunks to return (default: 6)", "default": 6},
            },
            "required": ["notebook_id", "query"],
        },
    },
    {
        "name": "get_notebook_sources",
        "description": "Lists all source documents (PDFs, Markdown, Web articles, YouTube transcripts) inside a specific notebook.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "notebook_id": {"type": "string", "description": "The target notebook ID"},
            },
            "required": ["notebook_id"],
        },
    },
    {
        "name": "get_source_chunks",
        "description": "Retrieves the chunked text passages and metadata for a specific document source.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_id": {"type": "string", "description": "The target source document ID"},
                "limit": {"type": "integer", "description": "Maximum chunks to retrieve (default: 20)", "default": 20},
            },
            "required": ["source_id"],
        },
    },
    {
        "name": "list_notes",
        "description": "Retrieves all personal user notes stored in a notebook.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "notebook_id": {"type": "string", "description": "The target notebook ID"},
            },
            "required": ["notebook_id"],
        },
    },
]


def handle_initialize(req_id: Any) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {},
                "resources": {},
            },
            "serverInfo": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION,
            },
        },
    }


def handle_list_tools(req_id: Any) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "tools": TOOLS_REGISTRY,
        },
    }


class InvalidParamsError(ValueError):
    """Raised when MCP tool or JSON-RPC parameters fail validation."""


def _require_non_empty_str(args: dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or not val.strip():
        raise InvalidParamsError(f"'{key}' must be a non-empty string.")
    return val.strip()


def _parse_limit(raw_limit: Any, default: int, min_val: int = 1, max_val: int = 50) -> int:
    if raw_limit is None:
        return default
    if isinstance(raw_limit, bool) or not isinstance(raw_limit, int):
        raise InvalidParamsError("'limit' must be an integer.")
    return max(min_val, min(max_val, raw_limit))


def call_tool(name: str, args: dict[str, Any], db: Session | None = None) -> Any:
    if not isinstance(name, str) or not name.strip():
        raise InvalidParamsError("Tool 'name' must be a non-empty string.")
    if not isinstance(args, dict):
        raise InvalidParamsError("'arguments' must be an object.")

    own_db = False
    if db is None:
        db = SessionLocal()
        own_db = True
    try:
        if name == "list_notebooks":
            notebooks = db.query(Notebook).order_by(Notebook.updated_at.desc()).all()
            result = []
            for nb in notebooks:
                s_count = db.query(func.count(Source.id)).filter(Source.notebook_id == nb.id).scalar() or 0
                n_count = db.query(func.count(Note.id)).filter(Note.notebook_id == nb.id).scalar() or 0
                result.append({
                    "id": nb.id,
                    "title": nb.title,
                    "created_at": nb.created_at.isoformat() if nb.created_at else "",
                    "updated_at": nb.updated_at.isoformat() if nb.updated_at else "",
                    "source_count": s_count,
                    "note_count": n_count,
                })
            return result

        elif name == "search_notebook":
            nb_id = _require_non_empty_str(args, "notebook_id")
            query = _require_non_empty_str(args, "query")
            limit = _parse_limit(args.get("limit"), default=6)

            context_str, citations = HybridRetriever.retrieve(
                query=query,
                notebook_id=nb_id,
                db=db,
                top_k=limit,
            )
            return {
                "context": context_str,
                "citations": citations,
            }

        elif name == "get_notebook_sources":
            nb_id = _require_non_empty_str(args, "notebook_id")
            sources = db.query(Source).filter(Source.notebook_id == nb_id).order_by(Source.created_at.desc()).all()
            return [
                {
                    "id": s.id,
                    "filename": s.filename,
                    "file_type": s.file_type,
                    "token_count": s.token_count,
                    "file_size": s.file_size,
                    "is_active": s.is_active,
                    "created_at": s.created_at.isoformat() if s.created_at else "",
                }
                for s in sources
            ]

        elif name == "get_source_chunks":
            src_id = _require_non_empty_str(args, "source_id")
            limit = _parse_limit(args.get("limit"), default=20)
            chunks = (
                db.query(Chunk)
                .filter(Chunk.source_id == src_id)
                .order_by(Chunk.page_number.asc(), Chunk.char_start.asc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "id": c.id,
                    "page_number": c.page_number,
                    "section_title": c.section_title,
                    "content": c.content,
                }
                for c in chunks
            ]

        elif name == "list_notes":
            nb_id = _require_non_empty_str(args, "notebook_id")
            notes = db.query(Note).filter(Note.notebook_id == nb_id).order_by(Note.created_at.desc()).all()
            return [
                {
                    "id": n.id,
                    "title": n.title,
                    "content": n.content,
                    "created_at": n.created_at.isoformat() if n.created_at else "",
                }
                for n in notes
            ]

        else:
            raise ValueError(f"Unknown tool name: '{name}'")
    finally:
        if own_db:
            db.close()


def handle_call_tool(req_id: Any, params: dict[str, Any], db: Session | None = None) -> dict[str, Any]:
    if not isinstance(params, dict):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": "Invalid params: 'params' must be an object"},
        }

    tool_name = params.get("name", "")
    raw_args = params.get("arguments", {})
    args = {} if raw_args is None else raw_args

    try:
        content_result = call_tool(tool_name, args, db=db)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(content_result, indent=2),
                    }
                ],
                "isError": False,
            },
        }
    except InvalidParamsError as e:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": f"Invalid params: {e}"},
        }
    except Exception as e:
        logger.error(f"Tool execution failed for '{tool_name}': {e}")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": f"Error executing tool '{tool_name}': {e}",
                    }
                ],
                "isError": True,
            },
        }


def run_stdio_server():
    """
    Main loop reading JSON-RPC 2.0 requests from stdin and responding to stdout.
    """
    logger.info("NotebookLM MCP Server started (listening on stdio)...")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
            continue

        if not isinstance(req, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
            continue

        req_id = req.get("id")
        method = req.get("method")
        if not isinstance(method, str) or not method:
            err_resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid Request: 'method' must be a non-empty string"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
            continue

        raw_params = req.get("params", {})
        params = {} if raw_params is None else raw_params
        if not isinstance(params, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: 'params' must be an object"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
            continue

        if method == "initialize":
            resp = handle_initialize(req_id)
        elif method == "tools/list":
            resp = handle_list_tools(req_id)
        elif method == "tools/call":
            resp = handle_call_tool(req_id, params)
        elif method == "notifications/initialized":
            # No-op notification per MCP spec
            continue
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {}}
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()

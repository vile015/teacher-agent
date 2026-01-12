from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
from typing import Any, Dict, List, Optional
import os

APP = FastAPI(title="Teacher MCP")

SAFE_BASE = Path(os.environ.get("SAFE_BASE", "/data/japanese_pdfs")).resolve()

# -------------------------
# Helpers (safe path)
# -------------------------
def _safe_join(rel_path: str) -> Path:
    """
    Convert a user-provided path into a safe absolute path under SAFE_BASE.
    Prevents path traversal.
    """
    rel_path = rel_path.strip().lstrip("/")
    p = (SAFE_BASE / rel_path).resolve()
    if not str(p).startswith(str(SAFE_BASE)):
        raise HTTPException(status_code=400, detail="Unsafe path")
    return p


# -------------------------
# Tool request schema
# -------------------------
class ToolCall(BaseModel):
    tool: str
    arguments: Dict[str, Any] = {}


# -------------------------
# Tool: fs.list
# -------------------------
def tool_fs_list(arguments: Dict[str, Any]) -> Dict[str, Any]:
    path = arguments.get("path", "")
    p = _safe_join(path)

    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Path not found: {p}")
    if not p.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a directory: {p}")

    entries = []
    for child in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        try:
            stat = child.stat()
            entries.append(
                {
                    "name": child.name,
                    "type": "dir" if child.is_dir() else "file",
                    "size": stat.st_size if child.is_file() else None,
                }
            )
        except Exception:
            entries.append({"name": child.name, "type": "unknown", "size": None})

    return {
        "base": str(SAFE_BASE),
        "path": str(p),
        "entries": entries,
    }


# -------------------------
# Tool: pdf.read_text
# -------------------------
def tool_pdf_read_text(arguments: Dict[str, Any]) -> Dict[str, Any]:
    from pypdf import PdfReader  # install in requirements.txt

    path = arguments.get("path")
    if not path:
        raise HTTPException(status_code=400, detail="Missing 'path'")

    p = _safe_join(path.replace(str(SAFE_BASE), "").lstrip("/")) if path.startswith(str(SAFE_BASE)) else _safe_join(path)
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail=f"PDF not found: {p}")
    if p.suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Only .pdf supported")

    try:
        reader = PdfReader(str(p))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append({"page": i + 1, "text": text})
        return {"path": str(p), "pages": pages}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read PDF: {e}")


TOOLS = {
    "fs.list": tool_fs_list,
    "pdf.read_text": tool_pdf_read_text,
}


# -------------------------
# API
# -------------------------
@APP.get("/health")
def health():
    return {"status": "ok", "base": str(SAFE_BASE)}


@APP.get("/tools/list")
def tools_list():
    return {
        "tools": [
            {"name": "fs.list", "description": "List files/folders under SAFE_BASE", "arguments": {"path": "string"}},
            {"name": "pdf.read_text", "description": "Extract text from a PDF under SAFE_BASE", "arguments": {"path": "string"}},
        ]
    }


@APP.post("/tools/call")
def tools_call(req: ToolCall):
    fn = TOOLS.get(req.tool)
    if not fn:
        raise HTTPException(status_code=404, detail=f"Tool not found: {req.tool}")
    return fn(req.arguments)

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
import requests
import os
from typing import Optional, Any, Dict

APP = FastAPI(title="MyGoInTokyo Teacher API")

MCP_URL = os.environ.get("MCP_URL", "http://mcp:3333")
API_KEY = os.environ.get("API_KEY", "Enter your API key here")
SAFE_BASE = os.environ.get("SAFE_BASE", "git /data/japanese_pdfs")

# OpenAI optional (won't crash if missing/quota)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "Enter your API key here").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

client = None
RateLimitError = None
APIError = None

if OPENAI_API_KEY:
    try:
        from openai import OpenAI
        from openai import RateLimitError as _RateLimitError
        from openai import APIError as _APIError

        client = OpenAI(api_key=OPENAI_API_KEY)
        RateLimitError = _RateLimitError
        APIError = _APIError
    except Exception:
        client = None


class TeachRequest(BaseModel):
    level: str        # "n4"
    category: str     # "n4_lessons" or "n4_kanji"
    pdf: str          # filename
    lesson: int
    question: str


def check_key(authorization: Optional[str]):
    if API_KEY and authorization != f"Bearer {API_KEY}":
        raise HTTPException(status_code=401, detail="Unauthorized")


def mcp_call(tool: str, arguments: Dict[str, Any], timeout: int = 90) -> Dict[str, Any]:
    r = requests.post(
        f"{MCP_URL}/tools/call",
        json={"tool": tool, "arguments": arguments},
        timeout=timeout,
    )
    if r.status_code != 200:
        raise HTTPException(status_code=500, detail={"mcp_error": r.text})
    return r.json()


@APP.get("/health")
def health():
    return {"status": "ok"}


# ✅ New: list PDFs in a category (uses MCP fs.list)
@APP.get("/teacher/list")
def list_pdfs(category: str, authorization: Optional[str] = Header(default=None)):
    check_key(authorization)

    # category must exist under SAFE_BASE
    data = mcp_call("fs.list", {"path": category})
    # filter only pdf files
    pdfs = [e["name"] for e in data.get("entries", []) if e.get("type") == "file" and e.get("name", "").lower().endswith(".pdf")]
    return {"category": category, "pdfs": pdfs}


def make_teacher_answer(level: str, lesson: int, question: str, pages: list[dict]) -> str:
    # If OpenAI isn't configured, return a local fallback
    joined = "\n\n".join([f"[Page {p['page']}]\n{(p.get('text') or '').strip()}" for p in pages])
    # keep response size sane
    joined_short = joined[:12000]

    if not client:
        return (
            "⚠️ OpenAI API not configured (or not available).\n\n"
            "Here is the extracted PDF text (trimmed):\n\n"
            + joined_short
        )

    prompt = (
        f"You are a Japanese teacher. Student level: {level}. Lesson: {lesson}.\n\n"
        f"Task: {question}\n\n"
        "Use ONLY the content below as reference.\n"
        "Explain simply, with 3-8 short examples.\n\n"
        f"CONTENT:\n{joined_short}"
    )

    try:
        resp = client.responses.create(
            model=OPENAI_MODEL,
            input=prompt,
        )
        return getattr(resp, "output_text", str(resp))

    except Exception as e:
        # handle quota / rate limit nicely
        if RateLimitError and isinstance(e, RateLimitError):
            return (
                "⚠️ OpenAI API quota not available.\n\n"
                "Here is the lesson content extracted from the PDF instead (trimmed):\n\n"
                + joined_short
            )
        if APIError and isinstance(e, APIError):
            return f"OpenAI API error: {e}\n\nFallback content:\n\n{joined_short}"
        return f"Unexpected LLM error: {e}\n\nFallback content:\n\n{joined_short}"


@APP.post("/teacher/lesson")
def teach_lesson(req: TeachRequest, authorization: Optional[str] = Header(default=None)):
    check_key(authorization)

    pdf_path = f"{SAFE_BASE}/{req.category}/{req.pdf}"

    data = mcp_call("pdf.read_text", {"path": pdf_path})
    pages = data.get("pages", [])
    if not pages:
        raise HTTPException(status_code=500, detail="No pages extracted from PDF")

    answer = make_teacher_answer(req.level, req.lesson, req.question, pages)

    return {
        "level": req.level,
        "category": req.category,
        "pdf": req.pdf,
        "lesson": req.lesson,
        "question": req.question,
        "answer": answer,
    }

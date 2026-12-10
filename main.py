import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

app = FastAPI(title="Sigma Academic Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/css", StaticFiles(directory=os.path.join(STATIC_DIR, "css")), name="css")
app.mount("/js", StaticFiles(directory=os.path.join(STATIC_DIR, "js")), name="js")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-neon")
UPDATES_TABLE = os.getenv("UPDATES_TABLE", "updates")
UPDATES_DB = Path(os.getenv("UPDATES_DB", os.path.join(os.path.dirname(__file__), "updates.sqlite3")))


def get_updates_db() -> sqlite3.Connection:
    UPDATES_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(UPDATES_DB)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            course TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'announcement',
            body TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


class UpdatePayload(BaseModel):
    title: str
    course: Optional[str] = ""
    category: Optional[str] = "announcement"
    body: str


class ChatPayload(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = []
    lang: Optional[str] = "ar"


def supabase_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
    }


@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "supabase_configured": bool(SUPABASE_URL and SUPABASE_SERVICE_KEY),
        "gemini_configured": bool(GEMINI_API_KEY),
        "updates_persisted": True,
    }


@app.get("/api/updates")
async def list_updates():
    if SUPABASE_URL and SUPABASE_SERVICE_KEY:
        url = f"{SUPABASE_URL}/rest/v1/{UPDATES_TABLE}?select=*&order=id.desc"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, headers=supabase_headers())
            if resp.status_code < 400:
                return resp.json()
        except httpx.HTTPError:
            pass

    with get_updates_db() as conn:
        rows = conn.execute(
            "SELECT id, title, course, category, body FROM updates ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/updates")
async def create_update(payload: UpdatePayload):
    if SUPABASE_URL and SUPABASE_SERVICE_KEY:
        url = f"{SUPABASE_URL}/rest/v1/{UPDATES_TABLE}"
        headers = {**supabase_headers(), "Prefer": "return=representation"}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, json=payload.model_dump(), headers=headers)
            if resp.status_code < 400:
                return resp.json()
        except httpx.HTTPError:
            pass

    with get_updates_db() as conn:
        cursor = conn.execute(
            "INSERT INTO updates (title, course, category, body) VALUES (?, ?, ?, ?)",
            (payload.title, payload.course or "", payload.category or "announcement", payload.body),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, title, course, category, body FROM updates WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return [dict(row)]


@app.post("/api/chat")
async def chat_with_sigma(payload: ChatPayload):
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is missing.")

    system_instruction = (
        "أنت سيجما (Sigma)، مساعد أكاديمي ذكي لطلاب الجامعة. أجب بوضوح ودقة وباللغة العربية."
        if payload.lang != "en"
        else "You are Sigma, a smart academic assistant for university students. Answer clearly and concisely in English."
    )

    contents = []
    for item in (payload.history or [])[-8:]:
        role = "user" if item.get("role") == "user" else "model"
        text = item.get("text", "")
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})

    if not contents or contents[-1]["parts"][0]["text"] != payload.message:
        contents.append({"role": "user", "parts": [{"text": payload.message}]})

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": contents,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(endpoint, params={"key": GEMINI_API_KEY}, json=body)

    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    candidates = data.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    reply = "".join(p.get("text", "") for p in parts if "text" in p).strip()
    return {"reply": reply or "لم يتم استلام نص من النموذج."}

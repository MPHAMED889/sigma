import os
import io
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from openai import OpenAI
from supabase import create_client, Client
from pypdf import PdfReader

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()

if not OPENAI_API_KEY:
    raise RuntimeError("Missing OPENAI_API_KEY environment variable")
if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
    raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_KEY environment variable")

openai_client = OpenAI(api_key=OPENAI_API_KEY)
supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

EMBEDDING_MODEL = "text-embedding-3-small"
CHAT_MODEL = "gpt-4o-mini"

app = FastAPI(title="Sigma Academic AI Assistant", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


class SignUpRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1)
    role: str = Field(default="student")
    department: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class IngestTextRequest(BaseModel):
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    course_code: Optional[str] = None
    doc_type: str = Field(default="lecture_note")
    source_authority: str = Field(default="professor")
    visibility_role: str = Field(default="student")
    academic_term: Optional[str] = None


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    course_code: Optional[str] = None
    top_k: int = Field(default=6, ge=1, le=12)


class UpdateRoleRequest(BaseModel):
    role: str
    department: Optional[str] = None


def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    token = authorization.split(" ", 1)[1].strip()
    try:
        user_resp = supabase.auth.get_user(token)
        user = getattr(user_resp, "user", None)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired session token")

        profile_res = supabase.table("profiles").select("*").eq("id", user.id).single().execute()
        profile = profile_res.data or {}
        return {
            "id": user.id,
            "email": user.email,
            "full_name": profile.get("full_name") or user.email,
            "role": profile.get("role", "student"),
            "department": profile.get("department"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Authentication failed: {str(e)}")


def require_staff(user: Dict[str, Any]) -> None:
    if user.get("role") not in ("professor", "ta", "admin"):
        raise HTTPException(status_code=403, detail="Only professors, TAs, or admins can perform this action")


def require_admin(user: Dict[str, Any]) -> None:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> List[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        if end < len(cleaned):
            split_pos = cleaned.rfind(" ", start, end)
            if split_pos > start + (chunk_size // 2):
                end = split_pos
        part = cleaned[start:end].strip()
        if part:
            chunks.append(part)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def generate_embeddings(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    resp = openai_client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in resp.data]


def extract_pdf_text(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        if txt.strip():
            pages_text.append(f"[صفحة {idx}]\n{txt.strip()}")
    return "\n\n".join(pages_text)


def store_chunks(
    *,
    title: str,
    raw_text: str,
    course_code: Optional[str],
    doc_type: str,
    source_authority: str,
    visibility_role: str,
    academic_term: Optional[str],
    uploaded_by: str,
) -> int:
    chunks = chunk_text(raw_text)
    if not chunks:
        return 0

    embeddings = generate_embeddings(chunks)
    rows = []
    for i, (chunk_content, emb) in enumerate(zip(chunks, embeddings)):
        rows.append({
            "title": title,
            "content": chunk_content,
            "chunk_index": i,
            "course_code": course_code.strip().upper() if course_code else None,
            "doc_type": doc_type,
            "source_authority": source_authority,
            "visibility_role": visibility_role,
            "academic_term": academic_term,
            "uploaded_by": uploaded_by,
            "embedding": emb,
        })

    batch_size = 50
    for i in range(0, len(rows), batch_size):
        supabase.table("knowledge_chunks").insert(rows[i:i + batch_size]).execute()

    return len(rows)


@app.get("/")
def serve_frontend():
    index_path = os.path.join("static", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Sigma API is running. Place UI in static/index.html"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "sigma"}


@app.post("/auth/signup")
def signup(req: SignUpRequest):
    safe_role = req.role if req.role in ("student", "ta", "professor") else "student"
    try:
        res = supabase.auth.sign_up({
            "email": req.email.strip(),
            "password": req.password,
            "options": {
                "data": {
                    "full_name": req.full_name.strip(),
                    "role": safe_role,
                    "department": req.department.strip() if req.department else None,
                }
            },
        })
        user = getattr(res, "user", None)
        session = getattr(res, "session", None)
        if not user:
            raise HTTPException(status_code=400, detail="Could not create user account")

        supabase.table("profiles").upsert({
            "id": user.id,
            "full_name": req.full_name.strip(),
            "role": safe_role,
            "department": req.department.strip() if req.department else None,
        }).execute()

        return {
            "message": "Account created successfully",
            "user": {
                "id": user.id,
                "email": user.email,
                "full_name": req.full_name.strip(),
                "role": safe_role,
                "department": req.department,
            },
            "access_token": getattr(session, "access_token", None),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Signup error: {str(e)}")


@app.post("/auth/login")
def login(req: LoginRequest):
    try:
        res = supabase.auth.sign_in_with_password({
            "email": req.email.strip(),
            "password": req.password,
        })
        session = getattr(res, "session", None)
        user = getattr(res, "user", None)
        if not session or not user:
            raise HTTPException(status_code=401, detail="Invalid email or password")

        profile_res = supabase.table("profiles").select("*").eq("id", user.id).single().execute()
        profile = profile_res.data or {}

        return {
            "access_token": session.access_token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "email": user.email,
                "full_name": profile.get("full_name") or user.email,
                "role": profile.get("role", "student"),
                "department": profile.get("department"),
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Login failed: {str(e)}")


@app.get("/me")
def get_me(user: Dict[str, Any] = Depends(get_current_user)):
    return {"user": user}


@app.post("/ingest/text")
def ingest_text(req: IngestTextRequest, user: Dict[str, Any] = Depends(get_current_user)):
    require_staff(user)
    authority = req.source_authority if req.source_authority in ("professor", "ta", "syllabus", "regulation") else "professor"
    visibility = req.visibility_role if req.visibility_role in ("student", "ta", "professor", "admin") else "student"

    inserted = store_chunks(
        title=req.title.strip(),
        raw_text=req.content,
        course_code=req.course_code,
        doc_type=req.doc_type,
        source_authority=authority,
        visibility_role=visibility,
        academic_term=req.academic_term,
        uploaded_by=user["id"],
    )
    if inserted == 0:
        raise HTTPException(status_code=400, detail="No valid text chunks generated from content")

    return {
        "status": "ingested",
        "title": req.title.strip(),
        "chunks_created": inserted,
        "source_authority": authority,
        "visibility_role": visibility,
    }


@app.post("/ingest/pdf")
async def ingest_pdf(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    course_code: Optional[str] = Form(default=None),
    doc_type: str = Form(default="syllabus"),
    source_authority: str = Form(default="professor"),
    visibility_role: str = Form(default="student"),
    academic_term: Optional[str] = Form(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
):
    require_staff(user)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a valid .pdf file")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty")

    extracted_text = extract_pdf_text(file_bytes)
    if not extracted_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract selectable text from PDF")

    doc_title = (title or file.filename).strip()
    authority = source_authority if source_authority in ("professor", "ta", "syllabus", "regulation") else "professor"
    visibility = visibility_role if visibility_role in ("student", "ta", "professor", "admin") else "student"

    inserted = store_chunks(
        title=doc_title,
        raw_text=extracted_text,
        course_code=course_code,
        doc_type=doc_type,
        source_authority=authority,
        visibility_role=visibility,
        academic_term=academic_term,
        uploaded_by=user["id"],
    )

    return {
        "status": "ingested",
        "filename": file.filename,
        "title": doc_title,
        "chunks_created": inserted,
        "source_authority": authority,
        "visibility_role": visibility,
    }


@app.post("/ask")
def ask_sigma(req: AskRequest, user: Dict[str, Any] = Depends(get_current_user)):
    q_embedding = generate_embeddings([req.question.strip()])[0]

    rpc_params = {
        "query_embedding": q_embedding,
        "user_role": user.get("role", "student"),
        "filter_course": req.course_code.strip().upper() if req.course_code else None,
        "match_count": req.top_k,
    }

    try:
        rpc_res = supabase.rpc("match_knowledge_chunks", rpc_params).execute()
        matches = rpc_res.data or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vector search failed: {str(e)}")

    if not matches:
        return {
            "answer": "لا تتوفر معلومة موثقة ومعتمدة لهذا الاستفسار ضمن المصادر المتاحة لصلاحياتك الحالية. يرجى مراجعة أستاذ المقرر أو اللائحة الرسمية.",
            "grounded": False,
            "sources": [],
        }

    context_blocks = []
    sources_summary = []
    for idx, item in enumerate(matches, start=1):
        title = item.get("title", "مصدر أكاديمي")
        authority = item.get("source_authority", "unknown")
        course = item.get("course_code") or "عام"
        similarity = round(float(item.get("similarity", 0.0)), 3)
        content = item.get("content", "")
        context_blocks.append(
            f"[مصدر {idx}] العنوان: {title} | المرجعية: {authority} | المقرر: {course} | التطابق: {similarity}\n{content}"
        )
        sources_summary.append({
            "source_number": idx,
            "id": item.get("id"),
            "title": title,
            "source_authority": authority,
            "course_code": course,
            "doc_type": item.get("doc_type"),
            "similarity": similarity,
        })

    system_prompt = (
        "أنت المساعد الأكاديمي الرسمي للجامعة (سيجما). "
        "التزم بقواعد صارمة لمنع الهلوسة:\n"
        "1. أجب فقط وبالاعتماد الكلي على المقاطع المرفقة في السياق أدناه.\n"
        "2. إذا لم تكن الإجابة موجودة بوضوح في السياق، قل صراحةً إن المعلومة غير متوفرة في المصادر المعتمدة ولا تخمّن أو تضف من خارجها.\n"
        "3. اذكر رقم المصدر مثل [مصدر 1] عند الاستناد إلى أي معلومة.\n"
        "4. فضّل المصادر الأعلى مرجعية (مثل regulation / syllabus / professor) عند وجود تفاصيل دقيقة.\n"
        "5. اجعل الإجابة واضحة ومنظمة ومباشرة باللغة العربية."
    )

    user_prompt = (
        f"السياق المعتمد:\n\n" + "\n\n---\n\n".join(context_blocks) +
        f"\n\nسؤال المستخدم ({user.get('role')}): {req.question.strip()}"
    )

    try:
        chat_res = openai_client.chat.completions.create(
            model=CHAT_MODEL,
            temperature=0.1,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        answer_text = chat_res.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM generation failed: {str(e)}")

    return {
        "answer": answer_text,
        "grounded": True,
        "sources": sources_summary,
    }


@app.get("/knowledge")
def list_knowledge(course_code: Optional[str] = None, user: Dict[str, Any] = Depends(get_current_user)):
    query = supabase.table("knowledge_chunks").select(
        "id, title, chunk_index, course_code, doc_type, source_authority, visibility_role, academic_term, created_at"
    ).order("created_at", desc=True).limit(100)

    if course_code:
        query = query.eq("course_code", course_code.strip().upper())

    res = query.execute()
    items = res.data or []

    role_rank = {"student": 1, "ta": 2, "professor": 3, "admin": 4}
    user_rank = role_rank.get(user.get("role", "student"), 1)

    filtered = [
        row for row in items
        if role_rank.get(row.get("visibility_role", "student"), 1) <= user_rank
    ]
    return {"items": filtered, "count": len(filtered)}


@app.delete("/knowledge/{chunk_id}")
def delete_knowledge(chunk_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    require_staff(user)
    try:
        supabase.table("knowledge_chunks").delete().eq("id", chunk_id).execute()
        return {"deleted": True, "id": chunk_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Delete failed: {str(e)}")


@app.get("/admin/users")
def list_users(user: Dict[str, Any] = Depends(get_current_user)):
    require_admin(user)
    res = supabase.table("profiles").select("*").order("created_at", desc=True).execute()
    return {"users": res.data or []}


@app.patch("/admin/users/{user_id}/role")
def update_user_role(user_id: str, req: UpdateRoleRequest, user: Dict[str, Any] = Depends(get_current_user)):
    require_admin(user)
    if req.role not in ("student", "ta", "professor", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role")
    payload: Dict[str, Any] = {"role": req.role}
    if req.department is not None:
        payload["department"] = req.department
    res = supabase.table("profiles").update(payload).eq("id", user_id).execute()
    return {"updated": True, "profile": res.data}

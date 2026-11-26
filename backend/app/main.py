from datetime import datetime
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.rag import RagEngine
from app.schemas import ChatRequest, ChatResponse, DocumentInfo


settings = get_settings()
engine = RagEngine(settings)

app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "documents": len(engine.documents),
        "chunks": len(engine.chunks),
        "llm_model": settings.llm_model,
    }


@app.post("/api/documents", response_model=DocumentInfo)
async def upload_document(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(413, "File exceeds the 25 MB limit")
    try:
        result = engine.ingest(file.filename or "document", content)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return DocumentInfo(
        id=result["id"],
        filename=result["filename"],
        type=result["type"],
        chunks=result["chunks"],
        uploaded_at=datetime.now(),
    )


@app.get("/api/documents", response_model=list[DocumentInfo])
def list_documents():
    return [
        DocumentInfo(
            id=item["id"],
            filename=item["filename"],
            type=item["type"],
            chunks=item["chunks"],
            uploaded_at=datetime.fromtimestamp(item["uploaded_at"]),
        )
        for item in engine.documents.values()
    ]


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    return engine.answer(request.question)

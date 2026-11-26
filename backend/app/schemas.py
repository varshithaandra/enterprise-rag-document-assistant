from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Source(BaseModel):
    document_id: str
    filename: str
    page: int | None = None
    snippet: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    confidence: Literal["high", "medium", "low"]
    retrieval_latency_ms: int
    generation_latency_ms: int


class DocumentInfo(BaseModel):
    id: str
    filename: str
    type: str
    chunks: int
    uploaded_at: datetime


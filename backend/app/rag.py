import asyncio
import time
from pathlib import Path
from threading import Lock
from uuid import uuid4

import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer, CrossEncoder
from openai import OpenAI

from app.config import Settings
from app.document_loader import chunk_pages, load_document


class RagEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.embedder = SentenceTransformer(settings.embedding_model)
        self.client = chromadb.PersistentClient(path=str(settings.data_dir / "chroma"))
        self.collection = self.client.get_or_create_collection(
            name="enterprise_documents",
            metadata={"hnsw:space": "cosine"},
        )
        self.documents: dict[str, dict] = {}
        self.chunks: dict[str, dict] = {}
        self.bm25: BM25Okapi | None = None
        self.reranker: CrossEncoder | None = None
        self.lock = Lock()
        self.llm = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.llm_base_url,
        )
        self._restore_index()

    def _restore_index(self) -> None:
        records = self.collection.get(include=["documents", "metadatas"])
        ids = records.get("ids", [])
        document_chunks: dict[str, int] = {}
        for i, record_id in enumerate(ids):
            metadata = records["metadatas"][i] or {}
            document_id = metadata.get("document_id")
            if document_id:
                self.chunks[record_id] = {
                    "text": records["documents"][i],
                    "document_id": document_id,
                    "filename": metadata.get("filename", ""),
                    "page": metadata.get("page"),
                }
                document_chunks[document_id] = document_chunks.get(document_id, 0) + 1
                if document_id not in self.documents:
                    filename = metadata.get("filename", "document")
                    suffix = Path(filename).suffix.lower().lstrip(".") or "document"
                    self.documents[document_id] = {
                        "id": document_id,
                        "filename": filename,
                        "type": suffix,
                        "chunks": 0,
                        "uploaded_at": 0,
                    }
        for document_id, chunk_count in document_chunks.items():
            self.documents[document_id]["chunks"] = chunk_count
        if self.chunks:
            self._build_bm25()

    def _build_bm25(self) -> None:
        corpus = [item["text"].lower().split() for item in self.chunks.values()]
        self.bm25 = BM25Okapi(corpus) if corpus else None

    def ingest(self, filename: str, file_bytes: bytes) -> dict:
        suffix = Path(filename).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise ValueError("Only PDF, DOCX, TXT, and Markdown files are supported")

        document_id = str(uuid4())
        upload_dir = self.settings.data_dir / "documents"
        upload_dir.mkdir(parents=True, exist_ok=True)
        path = upload_dir / f"{document_id}{suffix}"
        path.write_bytes(file_bytes)

        pages = load_document(path)
        chunks = chunk_pages(pages, self.settings.chunk_size, self.settings.chunk_overlap)
        if not chunks:
            raise ValueError("No readable text found in the document")

        ids = [f"{document_id}:{i}" for i in range(len(chunks))]
        texts = [chunk["text"] for chunk in chunks]
        embeddings = self.embedder.encode(texts, normalize_embeddings=True).tolist()
        metadatas = [
            {
                "document_id": document_id,
                "filename": filename,
                "page": chunk["page"] if chunk["page"] is not None else -1,
            }
            for chunk in chunks
        ]
        self.collection.add(ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas)

        with self.lock:
            for i, chunk in enumerate(chunks):
                self.chunks[ids[i]] = {
                    "text": chunk["text"],
                    "document_id": document_id,
                    "filename": filename,
                    "page": chunk["page"],
                }
            self.documents[document_id] = {
                "id": document_id,
                "filename": filename,
                "type": suffix.lstrip("."),
                "chunks": len(chunks),
                "uploaded_at": time.time(),
            }
            self._build_bm25()

        return self.documents[document_id]

    def retrieve(self, question: str) -> list[dict]:
        if not self.chunks:
            return []

        query_embedding = self.embedder.encode(question, normalize_embeddings=True).tolist()
        dense = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(self.settings.retrieval_k, len(self.chunks)),
        )
        dense_ids = dense["ids"][0]
        dense_scores = dense["distances"][0]

        bm25_scores = {}
        if self.bm25:
            scores = self.bm25.get_scores(question.lower().split())
            bm25_scores = {
                chunk_id: float(scores[i])
                for i, chunk_id in enumerate(self.chunks)
            }

        candidates = {}
        for rank, chunk_id in enumerate(dense_ids):
            candidates[chunk_id] = 0.7 * (1.0 - dense_scores[rank]) + 0.3 * min(
                bm25_scores.get(chunk_id, 0.0) / 10.0, 1.0
            )

        ranked = sorted(candidates.items(), key=lambda item: item[1], reverse=True)
        ranked_chunks = [
            {"chunk_id": chunk_id, "score": score, **self.chunks[chunk_id]}
            for chunk_id, score in ranked[:self.settings.retrieval_k]
        ]

        if len(ranked_chunks) > 1:
            try:
                if self.reranker is None:
                    self.reranker = CrossEncoder(self.settings.reranker_model)
                pairs = [(question, item["text"]) for item in ranked_chunks]
                rerank_scores = self.reranker.predict(pairs)
                for item, score in zip(ranked_chunks, rerank_scores):
                    item["score"] = float(score)
                ranked_chunks.sort(key=lambda item: item["score"], reverse=True)
            except Exception:
                pass

        return ranked_chunks[:self.settings.rerank_top_k]

    def answer(self, question: str) -> dict:
        retrieval_started = time.perf_counter()
        contexts = self.retrieve(question)
        retrieval_ms = int((time.perf_counter() - retrieval_started) * 1000)

        if not contexts:
            return {
                "answer": "I could not find any documents to answer this question. Upload a PDF, DOCX, TXT, or Markdown file first.",
                "sources": [],
                "confidence": "low",
                "retrieval_latency_ms": retrieval_ms,
                "generation_latency_ms": 0,
            }

        context_block = "\n\n".join(
            f"[Source {i + 1}: {item['filename']} page {item['page']}]\n{item['text']}"
            if item["page"] not in (None, -1)
            else f"[Source {i + 1}: {item['filename']}]\n{item['text']}"
            for i, item in enumerate(contexts)
        )
        prompt = (
            "Answer the user's question using only the context below. "
            "If the context is insufficient, say so. Cite sources inline as [Source 1], [Source 2], etc.\n\n"
            f"Context:\n{context_block}\n\nQuestion: {question}"
        )
        generation_started = time.perf_counter()
        completion = self.llm.chat.completions.create(
            model=self.settings.llm_model,
            messages=[
                {"role": "system", "content": "You are an enterprise document assistant. Be accurate, concise, and grounded in citations."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        generation_ms = int((time.perf_counter() - generation_started) * 1000)
        answer = completion.choices[0].message.content or "I could not generate an answer."

        best_score = contexts[0]["score"]
        confidence = "high" if best_score >= 0.75 else "medium" if best_score >= 0.35 else "low"
        sources = [
            {
                "document_id": item["document_id"],
                "filename": item["filename"],
                "page": item["page"] if item["page"] not in (None, -1) else None,
                "snippet": item["text"][:300],
            }
            for item in contexts
        ]
        return {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "retrieval_latency_ms": retrieval_ms,
            "generation_latency_ms": generation_ms,
        }


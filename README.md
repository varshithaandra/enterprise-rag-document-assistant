# Enterprise RAG Document Assistant

A production-style retrieval-augmented generation application for answering questions across enterprise PDFs, Word documents, text files, and Markdown. It combines dense vector retrieval with BM25 keyword search, cross-encoder reranking, grounded generation, source citations, and observable latency metrics.

## Why this project

This repository demonstrates practical AI Engineering skills:

- Document ingestion and robust text chunking
- Persistent vector storage and hybrid retrieval
- Cross-encoder reranking
- Grounded LLM answers with inline citations
- REST API design and React chat experience
- Dockerized local deployment
- Retrieval evaluation and automated tests

## Architecture

```text
React UI -> FastAPI -> Hybrid retriever -> LLM
                  |          |
                  |          +-> BM25 + Chroma + Cross-Encoder
                  |
                  +-> Persistent document/chunk store
```

## Features

- Upload PDF, DOCX, TXT, and Markdown files up to 25 MB
- Semantic and lexical retrieval with score fusion
- Cross-encoder reranking when available
- Page-aware citations and source excerpts
- Low/medium/high confidence indication
- Retrieval and generation latency metrics
- Persistent Chroma vector index
- Ollama for local generation or any OpenAI-compatible provider

## Run locally

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item ..\.env.example .env
uvicorn app.main:app --reload --port 8000
```

Install Ollama and pull the default model:

```powershell
ollama pull llama3.2
ollama serve
```

Open the API documentation at `http://localhost:8000/docs`.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The backend uses Ollama on the host. For Docker Desktop, `LLM_BASE_URL=http://host.docker.internal:11434/v1` can be used. Override it in `.env`.

## Evaluation

Add representative question/answer cases to `backend/eval/cases.json`, index the matching documents, then run:

```powershell
python backend/eval/evaluate.py
```

The script reports retrieval hit@k. Track the metric by dataset version rather than presenting one-time results as a guaranteed production score.

## Tests

```powershell
cd backend
pytest -q
```

## Resume-ready summary

**Enterprise RAG Document Assistant** - Built a full-stack enterprise document assistant with FastAPI, React, Chroma, BM25, BGE embeddings, cross-encoder reranking, and an OpenAI-compatible/Ollama LLM interface. Implemented PDF/DOCX ingestion, overlapping chunking, persistent indexing, hybrid retrieval, grounded citation generation, latency observability, Docker deployment, and retrieval evaluation.

## Production roadmap

- Add JWT/OIDC authentication and tenant-level document isolation
- Add async ingestion queues and webhook updates
- Encrypt document storage and secrets
- Add Prometheus/OpenTelemetry metrics and structured audit logs
- Add answer faithfulness and answer relevancy evaluation
- Introduce document permissions and role-based access control

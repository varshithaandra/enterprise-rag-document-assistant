import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API = "/api";

function App() {
  const [documents, setDocuments] = useState([]);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [uploading, setUploading] = useState(false);
  const [thinking, setThinking] = useState(false);
  const bottomRef = useRef(null);

  async function refreshDocuments() {
    const response = await fetch(`${API}/documents`);
    if (response.ok) setDocuments(await response.json());
  }

  useEffect(() => {
    refreshDocuments();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking]);

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${API}/documents`, { method: "POST", body: form });
    if (!response.ok) {
      const body = await response.json();
      alert(body.detail || "Upload failed");
    }
    await refreshDocuments();
    event.target.value = "";
    setUploading(false);
  }

  async function ask(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || thinking) return;
    setQuestion("");
    setMessages((current) => [...current, { role: "user", text: trimmed }]);
    setThinking(true);
    try {
      const response = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      if (!response.ok) throw new Error("The assistant could not process your request.");
      const data = await response.json();
      setMessages((current) => [...current, { role: "assistant", ...data }]);
    } catch (error) {
      setMessages((current) => [...current, { role: "assistant", text: error.message }]);
    } finally {
      setThinking(false);
    }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div>
            <h1>Document IQ</h1>
            <p>Enterprise knowledge</p>
          </div>
        </div>

        <label className="upload">
          <input type="file" accept=".pdf,.docx,.txt,.md" onChange={upload} />
          <span>{uploading ? "Indexing document..." : "+ Upload document"}</span>
        </label>
        <p className="upload-hint">PDF, DOCX, TXT or Markdown · up to 25 MB</p>

        <div className="document-heading">
          <span>Knowledge base</span>
          <b>{documents.length}</b>
        </div>
        <div className="documents">
          {documents.length === 0 ? (
            <p className="empty">No documents indexed</p>
          ) : (
            documents.map((document) => (
              <div className="document" key={document.id}>
                <div className="file-icon">{document.type.slice(0, 3).toUpperCase()}</div>
                <div>
                  <strong>{document.filename}</strong>
                  <span>{document.chunks} chunks</span>
                </div>
              </div>
            ))
          )}
        </div>
        <div className="status"><i /> Knowledge engine ready</div>
      </aside>

      <section className="chat">
        <header>
          <div>
            <p>Workspace</p>
            <h2>Ask your documents</h2>
          </div>
          <span className="secure"><i /> Private workspace</span>
        </header>

        <div className="conversation">
          {messages.length === 0 ? (
            <div className="welcome">
              <div className="welcome-icon">AI</div>
              <h3>What would you like to know?</h3>
              <p>Search across uploaded documents with grounded, cited answers.</p>
            </div>
          ) : (
            messages.map((message, index) =>
              message.role === "user" ? (
                <div className="user-message" key={index}><p>{message.text}</p></div>
              ) : (
                <article className="answer" key={index}>
                  <div className="answer-label">
                    <div className="assistant-avatar">AI</div>
                    <b>Document assistant</b>
                    {message.confidence && <span className={`confidence ${message.confidence}`}>{message.confidence} confidence</span>}
                  </div>
                  <p>{message.text || message.answer}</p>
                  {message.sources?.length > 0 && (
                    <>
                      <h4>Sources</h4>
                      <div className="sources">
                        {message.sources.map((source, sourceIndex) => (
                          <details key={source.document_id + sourceIndex}>
                            <summary>
                              [{sourceIndex + 1}] {source.filename}
                              {source.page ? ` - page ${source.page}` : ""}
                            </summary>
                            <p>{source.snippet}</p>
                          </details>
                        ))}
                      </div>
                      <div className="metrics">
                        <span>Retrieval {message.retrieval_latency_ms} ms</span>
                        <span>Generation {message.generation_latency_ms} ms</span>
                      </div>
                    </>
                  )}
                </article>
              )
            )
          )}
          {thinking && <div className="typing"><i /><i /><i /></div>}
          <div ref={bottomRef} />
        </div>

        <form className="composer" onSubmit={ask}>
          <div className="composer-row">
            <input
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask a question about your documents..."
              aria-label="Ask a question"
            />
            <button type="submit" disabled={!question.trim() || thinking} aria-label="Send">↑</button>
          </div>
          <p>Answers are generated from your indexed documents. Verify important details with the cited sources.</p>
        </form>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);


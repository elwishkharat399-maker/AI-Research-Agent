import { useState } from "react";
import { ArrowUp, MessageSquare, Sparkles, ChevronDown } from "lucide-react";
import { post } from "../services/api";
import Markdown from "./Markdown";
import { ErrorNotice, Spinner } from "./Primitives";

export default function Chat({ session, onUpdate, onBusyChange = () => {}, disabled = false }) {
  const [question, setQuestion] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [errorDiagnostics, setErrorDiagnostics] = useState(null);
  async function send(value = question) {
    if (!value.trim() || busy || disabled) return;
    setBusy(true);
    onBusyChange(true);
    setError("");
    setErrorDiagnostics(null);
    try {
      const answer = await post("/chat", {
        session_id: session.id,
        question: value,
      });
      onUpdate((current) =>
        current?.id === session.id
          ? {
              ...current,
              chat: [...current.chat, { role: "user", content: value }, answer],
            }
          : current,
      );
      setQuestion("");
    } catch (e) {
      setError(e.message);
      setErrorDiagnostics(e.diagnostics || null);
    } finally {
      setBusy(false);
      onBusyChange(false);
    }
  }
  return (
    <section className="chat-panel" aria-label="Follow-up chat">
      <div className="section-heading">
        <MessageSquare size={18} />
        <h2>Continue the conversation</h2>
        <span className="context-label">
          <span />
          Grounded in this session
        </span>
      </div>
      <p className="muted text-sm">
        Explore a finding, compare sources, or ask about your documents.
      </p>
      <div className="chat-messages" aria-live="polite">
        {session.chat.map((message, i) => (
          <div className={`chat-message ${message.role}`} key={i}>
            <div className="message-label">
              {message.role === "user" ? (
                "You"
              ) : (
                <>
                  <Sparkles size={13} /> Research Agent
                </>
              )}
            </div>
            <Markdown>{message.content}</Markdown>
            {message.evidence && (
              <details className="chat-evidence">
                <summary>
                  <ChevronDown size={13} /> Retrieved evidence
                </summary>
                <pre>{message.evidence}</pre>
              </details>
            )}
            {message.diagnostics && (
              <details className="chat-evidence">
                <summary><ChevronDown size={13} /> Retrieval diagnostics</summary>
                <pre>{JSON.stringify(message.diagnostics, null, 2)}</pre>
              </details>
            )}
          </div>
        ))}
      </div>
      {busy && (
        <Spinner
          label={
            session.mode === "demo"
              ? "Retrieving demo evidence…"
              : "Retrieving evidence and preparing an answer…"
          }
        />
      )}
      {!session.chat.length && (
        <div className="suggestion-row">
          {[
            "Explain the second finding",
            "Compare these two sources",
            "What are the limitations?",
            "Summarize this in 5 points",
          ].map((q) => (
            <button key={q} disabled={busy || disabled} onClick={() => send(q)}>
              {q}
            </button>
          ))}
        </div>
      )}
      <ErrorNotice message={error} />
      {errorDiagnostics && <details className="chat-evidence">
        <summary><ChevronDown size={13} /> Retrieval diagnostics</summary>
        <pre>{JSON.stringify(errorDiagnostics, null, 2)}</pre>
      </details>}
      <form
        className="chat-input"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <input
          aria-label="Follow-up question"
          placeholder="Ask a follow-up question…"
          maxLength={2000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy || disabled}
        />
        <button
          className="send-button"
          aria-label="Send question"
          disabled={busy || disabled || !question.trim()}
        >
          <ArrowUp size={18} />
        </button>
      </form>
      <p className="fine-print">
        {session.mode === "demo"
          ? "Demo answers show retrieved excerpts. Switch to Live in a new session for LLM answers."
          : "Answers quote selected source statements to preserve qualifiers. Quotations do not independently verify claims."}
      </p>
    </section>
  );
}

import {
  AlertCircle,
  FlaskConical,
  LoaderCircle,
  BookOpen,
  X,
} from "lucide-react";
export function Mark({ small = false }) {
  return (
    <span className={`brand-mark ${small ? "small" : ""}`}>
      <BookOpen size={small ? 18 : 23} strokeWidth={1.6} />
    </span>
  );
}
export function ErrorNotice({ message, onClose }) {
  return message ? (
    <div className="error-notice" role="alert">
      <AlertCircle size={18} />
      <span>{message}</span>
      {onClose && (
        <button
          className="icon-button"
          aria-label="Dismiss error"
          onClick={onClose}
        >
          <X size={16} />
        </button>
      )}
    </div>
  ) : null;
}
export function DemoNotice({ mode }) {
  return mode === "demo" ? (
    <div className="demo-notice">
      <FlaskConical size={15} />
      <span>
        <strong>Offline demo</strong>
        <span className="dot-separator">·</span>Synthetic web evidence and
        deterministic responses. No live search or LLM.
      </span>
    </div>
  ) : null;
}
export function Spinner({ label = "Loading…" }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="spin" size={20} />
      {label}
    </div>
  );
}
export function StatusBadge({ status }) {
  return <span className={`status-badge ${status}`}>{status}</span>;
}

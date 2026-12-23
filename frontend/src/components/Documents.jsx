import { FileText, Upload, ChevronDown, X } from "lucide-react";
export function UploadArea({
  documents = [],
  onFiles,
  onRemove,
  busy,
  disabled = false,
}) {
  return (
    <div>
      <label
        className={`upload-area ${busy || disabled ? "disabled" : ""}`}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          if (!busy && !disabled) onFiles([...e.dataTransfer.files]);
        }}
      >
        <span className="upload-icon">
          <Upload size={19} />
        </span>
        <span>
          <strong>
            {busy
              ? "Extracting and indexing your PDFs…"
              : "Bring your own evidence"}
          </strong>
          <span>
            Drop PDFs here or <em>browse files</em>{" "}
            <span className="upload-limit">· Up to 5 files, 10 MB each</span>
          </span>
        </span>
        <input
          aria-label="Upload PDFs"
          type="file"
          accept=".pdf,application/pdf"
          multiple
          disabled={busy || disabled}
          onChange={(e) => {
            onFiles([...e.target.files]);
            e.target.value = "";
          }}
        />
      </label>
      {documents.length > 0 && (
        <div className="document-chips">
          {documents.map((doc) => (
            <span key={doc.id}>
              <FileText size={14} />
              {doc.name}
              <small>{doc.indexed_pages} pages</small>
              {onRemove && <button type="button" className="icon-button" aria-label={`Remove ${doc.name}`} disabled={busy || disabled} onClick={() => onRemove(doc.id)}><X size={13} /></button>}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
export function DocumentEvidence({ documents = [] }) {
  return (
    <div className="document-evidence">
      {documents.length ? (
        documents.map((doc) => (
          <details key={doc.id} className="document-card">
            <summary>
              <FileText size={18} />
              <span>
                <strong>{doc.name}</strong>
                <small>{doc.indexed_pages} indexed pages</small>
              </span>
              <ChevronDown size={15} />
            </summary>
            <div className="document-pages">
              {doc.pages.map((p, i) => (
                <div key={i}>
                  <span className="eyebrow">{p.location}</span>
                  <p>{p.excerpt}</p>
                </div>
              ))}
            </div>
          </details>
        ))
      ) : (
        <p className="muted text-sm">
          No PDFs in this session. Add evidence when starting a new research
          project.
        </p>
      )}
    </div>
  );
}

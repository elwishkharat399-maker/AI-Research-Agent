import { ExternalLink, Globe2, FileText } from "lucide-react";
import { domainOf } from "../lib/utils";
import { useIsPrint } from "../hooks/useIsPrint";

export default function Sources({ sources = [] }) {
  const isPrint = useIsPrint();
  return (
    <div className="source-list">
      {sources.map((source) => (
        <article
          className="source-card"
          key={source.id}
          id={isPrint ? `sidebar-source-${source.id}` : `source-${source.id}`}
          tabIndex={-1}
        >
          <div className="source-top">
            <span className="source-number">{source.id}</span>
            <span>
              {source.kind === "pdf" ? (
                <FileText size={12} />
              ) : (
                <Globe2 size={12} />
              )}{" "}
              {domainOf(source)}
            </span>
          </div>
          <h3>{source.title}</h3>
          <small>{({search_excerpt: "Search excerpt only", extracted_page_text: "Provider-extracted page text", pdf_text: "Uploaded PDF text", synthetic_fixture: "Offline synthetic fixture"})[source.provenance] || "Collection provenance not recorded"}</small>
          <p>
            {source.text.slice(0, 220)}
            {source.text.length > 220 ? "…" : ""}
          </p>
          {source.kind === "web" ? (
            <a href={source.location} target="_blank" rel="noopener noreferrer">
              Open source <ExternalLink size={12} />
            </a>
          ) : (
            <small>{source.location}</small>
          )}
          <details>
            <summary>View evidence</summary>
            <pre>{source.text}</pre>
          </details>
        </article>
      ))}
    </div>
  );
}

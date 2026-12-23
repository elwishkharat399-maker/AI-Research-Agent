import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Bookmark,
  Download,
  FileJson,
  Printer,
  BookOpen,
  Activity,
  Globe2,
  FileText,
  ArrowUpRight,
} from "lucide-react";
import { useResearch } from "../hooks/useResearch";
import { api, downloadReport, notifyChange } from "../services/api";
import { isRunning, dateLabel, depthLabel } from "../lib/utils";
import {
  DemoNotice,
  ErrorNotice,
  Spinner,
  StatusBadge,
} from "../components/Primitives";
import Progress from "../components/Progress";
import Markdown, { reportSections } from "../components/Markdown";
import Sources from "../components/Sources";
import Chat from "../components/Chat";
import { DocumentEvidence } from "../components/Documents";

export default function ResearchPage() {
  const { id } = useParams();
  const { session, setSession, error, retry } = useResearch(id);
  const [tab, setTab] = useState("report"),
    [actionError, setActionError] = useState(""),
    [sources, setSources] = useState([]),
    [saving, setSaving] = useState(false);
  useEffect(() => {
    setTab("report");
    setActionError("");
    setSources([]);
  }, [id]);
  useEffect(() => {
    if (!session || session.id !== id) return;
    let alive = true;
    if (session.result) {
      setSources(session.result.sources);
      notifyChange();
    } else if (session.documents.length) {
      api(`/research/${id}/sources`)
        .then((data) => alive && setSources(data))
        .catch((e) => alive && setActionError(e.message));
    }
    return () => { alive = false; };
  }, [id, session?.id, session?.status, session?.documents.length]);
  if (error)
    return (
      <div className="page-container">
        <ErrorNotice message={error} />
        <button className="secondary-button" onClick={retry}>
          Retry connection
        </button>
      </div>
    );
  if (!session)
    return (
      <div className="page-container">
        <Spinner label="Opening your research…" />
      </div>
    );
  async function save() {
    setSaving(true);
    try {
      const updated = await api(`/research/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ saved: !session.saved }),
      });
      setSession(updated);
      notifyChange();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setSaving(false);
    }
  }
  async function download(format) {
    try {
      await downloadReport(id, format);
    } catch (e) {
      setActionError(e.message);
    }
  }
  const done = session.status === "completed";
  return (
    <div className="page-container research-page page-enter">
      <div className="report-heading">
        <Link className="back-link" to="/history">
          <ArrowLeft size={14} /> All research
        </Link>
        <StatusBadge status={session.status} />
      </div>
      <div className="report-title-row">
        <div>
          <div className="eyebrow">
            {depthLabel(session.depth).toUpperCase()} RESEARCH <span> / </span>
            {dateLabel(session.created_at)}
          </div>
          <h1>{session.topic || "Your PDF workspace"}</h1>
        </div>
        {done && (
          <button
            className={`secondary-button save-button ${session.saved ? "is-saved" : ""}`}
            disabled={saving}
            onClick={save}
          >
            <Bookmark
              size={16}
              fill={session.saved ? "currentColor" : "none"}
            />
            {session.saved ? "Saved" : "Save report"}
          </button>
        )}
      </div>
      <DemoNotice mode={session.mode} />
      {done && <div className="report-metadata"><span><Globe2 size={13} />{sources.filter((s) => s.kind === "web").length} web sources</span><span><FileText size={13} />{session.documents.length} documents</span><span><BookOpen size={13} />{Math.max(1, Math.ceil(session.result.report.split(/\s+/).length / 220))} min read</span></div>}
      <ErrorNotice message={actionError} />
      {session.status === "failed" && (
        <div className="failure-panel">
          <ErrorNotice message={session.error} />
          <p>
            Your activity log is retained below. Start a new research session to
            try again.
          </p>
          <Link className="primary-button" to="/">
            New Research <ArrowUpRight size={15} />
          </Link>
        </div>
      )}
      {isRunning(session) || session.status === "failed" ? (
        <Progress session={session} />
      ) : done ? (
        <>
          <div className="results-toolbar">
            <div className="tabs" role="tablist" aria-label="Research views" onKeyDown={(event) => {
              const controls = [...event.currentTarget.querySelectorAll('[role="tab"]')];
              const current = controls.indexOf(document.activeElement);
              const next = event.key === "Home" ? 0 : event.key === "End" ? controls.length - 1
                : event.key === "ArrowRight" ? (current + 1) % controls.length
                  : event.key === "ArrowLeft" ? (current + controls.length - 1) % controls.length : null;
              if (next !== null) { event.preventDefault(); controls[next].click(); controls[next].focus(); }
            }}>
              <button
                role="tab"
                id="report-tab"
                aria-controls="research-view"
                tabIndex={tab === "report" ? 0 : -1}
                aria-selected={tab === "report"}
                className={tab === "report" ? "active" : ""}
                onClick={() => setTab("report")}
              >
                <BookOpen size={16} />
                Research report
              </button>
              <button
                role="tab"
                id="activity-tab"
                aria-controls="research-view"
                tabIndex={tab === "activity" ? 0 : -1}
                aria-selected={tab === "activity"}
                className={tab === "activity" ? "active" : ""}
                onClick={() => setTab("activity")}
              >
                <Activity size={16} />
                Agent activity
              </button>
            </div>
            <div className="export-actions">
              <button
                onClick={() => download("markdown")}
                title="Download Markdown"
                aria-label="Download Markdown"
              >
                <Download size={15} />
                <span>Markdown</span>
              </button>
              <button
                onClick={() => download("json")}
                title="Download JSON"
                aria-label="Download JSON"
              >
                <FileJson size={15} />
                <span>JSON</span>
              </button>
              <button
                onClick={() => {
                  flushSync(() => setTab("report"));
                  window.print();
                }}
                title="Print or save as PDF"
                aria-label="Print or save as PDF"
              >
                <Printer size={15} />
                <span>PDF</span>
              </button>
            </div>
          </div>
          <div className="results-grid">
            <div className="results-main">
              <div id="research-view" role="tabpanel" aria-labelledby={`${tab}-tab`} tabIndex={0}>
              {tab === "report" ? (
                <article className="report-paper" id="research-report">
                  <div className="report-paper-label">
                    <span className="eyebrow">RESEARCH BRIEF</span>
                    <span>{sources.length} evidence records</span>
                  </div>
                  <p className="evidence-notice" role="note">
                    Citation IDs identify evidence records; they do not verify scientific accuracy.
                    {session.result.evidence_review
                      ? " The evidence audit distinguishes wording matches from semantic support, which has not been assessed."
                      : " This saved report predates the evidence audit; its source coverage has not been checked."}
                  </p>
                  <Markdown>{session.result.report}</Markdown>
                </article>
              ) : (
                <>
                  <Progress session={session} />
                  <section className="analysis-notes">
                    <h2>Source analysis</h2>
                    {session.result.analyses?.map((note, i) => (
                      <Markdown key={i}>{note}</Markdown>
                    ))}
                  </section>
                </>
              )}
              </div>
              <div className="no-print">
                <Chat key={id} session={session} onUpdate={setSession} />
              </div>
            </div>
            <aside className="evidence-sidebar no-print">
              {tab === "report" && <nav className="report-outline" aria-label="Report sections"><span className="eyebrow">IN THIS REPORT</span>{reportSections(session.result.report).map((section) => <a key={section.id} href={`#${section.id}`}>{section.title}</a>)}</nav>}
              <div className="section-heading">
                <Globe2 size={17} />
                <h2>Evidence library</h2>
                <span className="count-badge">{sources.length}</span>
              </div>
              <p className="muted text-xs mb-4">
                Trace the ideas back to their sources.
              </p>
              <Sources sources={sources} />
              <div className="section-heading mt-7">
                <FileText size={17} />
                <h2>PDF documents</h2>
              </div>
              <DocumentEvidence documents={session.documents} />
            </aside>
          </div>
        </>
      ) : (
        <section className="draft-workspace">
          <div className="section-heading">
            <FileText size={18} />
            <h2>Document evidence</h2>
          </div>
          <DocumentEvidence documents={session.documents} />
          {sources.length > 0 && (
            <>
              <Sources sources={sources} />
              <Chat key={id} session={session} onUpdate={setSession} />
            </>
          )}
          <p className="muted mt-6">
            This is a document-only session. Start a new research workspace to
            add a topic.
          </p>
          <Link className="secondary-button mt-3" to="/">
            New research <ArrowUpRight size={14} />
          </Link>
        </section>
      )}
    </div>
  );
}

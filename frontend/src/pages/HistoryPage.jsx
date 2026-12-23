import { useState } from "react";
import { Link } from "react-router-dom";
import { Search, ArrowUpRight, Plus, Bookmark, History } from "lucide-react";
import { useHistory } from "../hooks/useResearch";
import { dateLabel, depthLabel } from "../lib/utils";
import { ErrorNotice, Spinner, StatusBadge } from "../components/Primitives";
export default function HistoryPage({ saved = false }) {
  const { items, error, loading } = useHistory(saved),
    [query, setQuery] = useState(""), [filter, setFilter] = useState("all");
  const filtered = items.filter((item) =>
    (item.topic || "PDF workspace").toLowerCase().includes(query.toLowerCase()) && (filter === "all" || (filter === "active" ? ["running", "queued"].includes(item.status) : item.status === filter)),
  );
  return (
    <div className="page-container library-page page-enter">
      <div className="page-kicker">THE RESEARCH LIBRARY</div>
      <div className="library-heading">
        <div>
          <h1>{saved ? "Saved reports" : "Research history"}</h1>
          <p className="muted">
            {saved
              ? "The findings you want to come back to."
              : "Pick up a question where you left it."}
          </p>
        </div>
        <Link className="primary-button" to="/">
          <Plus size={16} />
          New Research
        </Link>
      </div>
      <div className="library-search">
        <Search size={17} />
        <input
          aria-label="Search research history"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search your research…"
        />
        <span>
          {filtered.length} {filtered.length === 1 ? "session" : "sessions"}
        </span>
      </div>
      <ErrorNotice message={error} />
      <div className="library-filters" role="group" aria-label="Filter research by status">{[["all", "All research"], ["completed", "Completed"], ["active", "In progress"], ["draft", "PDF drafts"], ["failed", "Needs attention"]].map(([value, label]) => <button key={value} className={filter === value ? "active" : ""} aria-pressed={filter === value} onClick={() => setFilter(value)}>{label}</button>)}</div>
      {loading ? (
        <Spinner />
      ) : filtered.length ? (
        <div className="history-grid">
          {filtered.map((item) => (
            <Link
              className="history-card"
              key={item.id}
              to={item.status === "draft" ? `/?draft=${item.id}` : `/research/${item.id}`}
            >
              <div>
                <StatusBadge status={item.status} />
                {item.saved && <Bookmark size={16} />}
              </div>
              <h2>{item.topic || "PDF workspace"}</h2>
              <p>
                {depthLabel(item.depth)} research <span>·</span>{" "}
                {item.mode === "demo" ? "Synthetic demo" : "Live research"}
              </p>
              <footer>
                <span>{dateLabel(item.created_at)}</span>
                <ArrowUpRight size={18} />
              </footer>
            </Link>
          ))}
        </div>
      ) : (
        <div className="empty-state">
          {saved ? <Bookmark size={32} /> : <History size={32} />}
          <h2>
            {query || filter !== "all"
              ? "No matching research"
              : saved
                ? "Keep your best findings close"
                : "Your next question starts here"}
          </h2>
          <p>
            {saved
              ? "Save a completed report to find it here."
              : "Start a research session and it will appear here."}
          </p>
          <Link className="secondary-button" to="/">
            Explore a question <ArrowUpRight size={15} />
          </Link>
        </div>
      )}
    </div>
  );
}

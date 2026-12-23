import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, ArrowUpRight, BookOpen, Globe2, FileText, LoaderCircle, SlidersHorizontal, Check, Plus } from "lucide-react";
import { api, post, notifyChange } from "../services/api";
import { useHistory } from "../hooks/useResearch";
import { UploadArea, DocumentEvidence } from "../components/Documents";
import Chat from "../components/Chat";
import { DemoNotice, ErrorNotice, StatusBadge } from "../components/Primitives";
import { dateLabel } from "../lib/utils";

const depths = [
  { id: "quick", title: "Quick", description: "Get your bearings", budget: "1 query · 3 sources", queries: 1, sources: 3 },
  { id: "deep", title: "Deep", description: "Connect the evidence", budget: "3 queries · 6 sources", queries: 3, sources: 6 },
  { id: "comprehensive", title: "Very Deep", description: "Explore every angle", budget: "5 queries · 8 sources", queries: 5, sources: 8 },
];
const examples = [
  { label: "TECHNOLOGY", text: "Where do autonomous AI agents still need human oversight?" },
  { label: "ENVIRONMENT", text: "What are the trade-offs of renewable energy storage?" },
  { label: "EDUCATION", text: "How does AI-assisted learning affect student outcomes?" },
];

export default function NewResearch({ mode, setMode }) {
  const [params] = useSearchParams();
  const draftId = params.get("draft");
  const [topic, setTopic] = useState(() => draftId ? "" : sessionStorage.getItem("research-topic") || "");
  const [depth, setDepth] = useState("deep"), [domains, setDomains] = useState("");
  const [session, setSession] = useState(null), [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false), [removing, setRemoving] = useState(false);
  const [chatting, setChatting] = useState(false);
  const [loadingDraft, setLoadingDraft] = useState(Boolean(draftId)), [error, setError] = useState("");
  const [config, setConfig] = useState(null), [configError, setConfigError] = useState("");
  const creation = useRef(null), topicInput = useRef(null);
  const { items } = useHistory();
  const navigate = useNavigate();
  const selected = depths.find((d) => d.id === depth);
  const locked = busy || uploading || removing || loadingDraft || chatting;
  useEffect(() => { api("/config").then(setConfig).catch(() => setConfigError("Service configuration could not be loaded. Check the backend connection and refresh.")); }, []);
  useEffect(() => { sessionStorage.setItem("research-topic", topic); }, [topic]);
  useEffect(() => {
    if (!draftId) return;
    let alive = true;
    api(`/research/${draftId}`).then((data) => {
      if (!alive) return;
      if (data.status !== "draft") { navigate(`/research/${data.id}`, { replace: true }); return; }
      setSession(data); setMode(data.mode); setTopic(data.topic); setDepth(data.depth); setDomains(data.domains.join(", "));
    }).catch((e) => alive && setError(e.message)).finally(() => alive && setLoadingDraft(false));
    return () => { alive = false; };
  }, [draftId]);
  async function ensureSession() {
    if (session) return session;
    if (!creation.current) creation.current = post("/sessions", { mode }).then((data) => {
      setSession(data); notifyChange(); return data;
    }).finally(() => { creation.current = null; });
    return creation.current;
  }
  async function upload(files) {
    if (!files.length || locked) return;
    if ((session?.documents.length || 0) + files.length > 5) { setError("Upload at most five PDFs per workspace."); return; }
    if (files.some((f) => !f.name.toLowerCase().endsWith(".pdf") || f.size > 10 * 1024 * 1024)) {
      setError("Choose PDF files no larger than 10 MB each."); return;
    }
    setUploading(true); setError("");
    try {
      let current = await ensureSession();
      for (const file of files) {
        const data = new FormData(); data.append("session_id", current.id); data.append("file", file);
        current = (await api("/upload", { method: "POST", body: data })).session;
        setSession(current);
      }
      notifyChange();
    } catch (e) { setError(e.message); } finally { setUploading(false); }
  }
  async function removeDocument(documentId) {
    setRemoving(true); setError("");
    try {
      setSession(await api(`/research/${session.id}/documents/${documentId}`, { method: "DELETE" }));
      notifyChange();
    } catch (e) { setError(e.message); } finally { setRemoving(false); }
  }
  async function start(e) {
    e.preventDefault();
    if (!topic.trim() || locked) return;
    setBusy(true); setError("");
    try {
      const current = await ensureSession();
      await post("/research", { session_id: current.id, topic, depth, domains: domains.split(",").map((s) => s.trim()).filter(Boolean) });
      sessionStorage.removeItem("research-topic"); notifyChange(); navigate(`/research/${current.id}`);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  function switchMode(value) {
    if (value === mode || locked) return;
    setMode(value); setSession(null); setError("");
    if (draftId) navigate("/");
  }
  const missingLiveConfig = config && mode === "live" && (!config.tavily_configured || (config.llm_provider === "openai_compatible" && !config.hosted_key_configured));
  const recent = items.filter((item) => item.topic).slice(0, 3);
  return (
    <div className="new-page page-enter">
      <header className="workspace-intro">
        <div>
          <div className="page-kicker"><span className="edition-line" /> EVIDENCE WORKSPACE</div>
          <h1>Follow a question.<br /><em>Find a clearer answer.</em></h1>
          <p className="hero-description">Build a focused brief, compare evidence, and follow every finding back to its source.</p>
        </div>

      </header>
      <div className="desk-grid">
        <div className="brief-column">
          <form className="research-composer" onSubmit={start}>
            <div className="composer-top"><span><span className="step-index">01</span> Research brief</span>
              <div className="mode-switch" aria-label="Research mode">
                {["demo", "live"].map((value) => <button key={value} type="button" aria-pressed={mode === value} className={mode === value ? "active" : ""} disabled={locked} onClick={() => switchMode(value)}>{value === "demo" ? "Demo" : "Live"}</button>)}
              </div>
            </div>
            <div className="question-field">
              <label htmlFor="research-question">What would you like to understand?</label>
              <textarea id="research-question" ref={topicInput} aria-label="Research question" placeholder="For example, how is AI changing the way students learn?" maxLength={500} value={topic} onChange={(e) => setTopic(e.target.value)} disabled={locked} rows={3} />
              <div className="composer-bottom"><span>Be specific. A focused question gives you a better report.</span><span>{topic.length}/500</span></div>
            </div>
            <div className="composer-options">
              <div className="field-heading"><span><span className="step-index">02</span> How deep should we go?</span><span>Research scope</span></div>
              <div className="depth-grid" role="group" aria-label="Research depth">
                {depths.map((item) => <button key={item.id} type="button" aria-pressed={depth === item.id} disabled={locked} className={`depth-option ${depth === item.id ? "selected" : ""}`} onClick={() => setDepth(item.id)}><span className="depth-title">{item.title}<span className="radio-dot">{depth === item.id && <Check size={10} />}</span></span><span>{item.description}</span><small>{item.budget}</small></button>)}
              </div>
              <div className="field-heading"><span><span className="step-index">03</span> Add your own material</span><span>Optional</span></div>
              <UploadArea documents={session?.documents} onFiles={upload} onRemove={removeDocument} busy={uploading} disabled={locked} />
              <details className="source-preferences"><summary><SlidersHorizontal size={14} /> Source preferences <Plus size={13} /></summary><label htmlFor="domains">Limit live searches to these domains</label><input id="domains" value={domains} onChange={(e) => setDomains(e.target.value)} disabled={locked} placeholder="nature.com, arxiv.org" /><p>Up to five domains, separated by commas. Applies to live research.</p></details>
              {missingLiveConfig && <div className="setup-notice">Live research needs configured search and model services. <Link to="/settings">Review settings <ArrowUpRight size={12} /></Link></div>}
              <ErrorNotice message={configError} /><ErrorNotice message={error} onClose={() => setError("")} />
              <div className="composer-actions"><span><Globe2 size={14} />{mode === "demo" ? "Sample evidence · no API calls" : "Web sources + your documents"}</span><button className="primary-button" type="submit" disabled={locked || !topic.trim()}>{busy ? <LoaderCircle size={17} className="spin" /> : null}{busy ? "Starting research…" : "Start Research"}<ArrowRight size={16} /></button></div>
            </div>
          </form>
          <DemoNotice mode={mode} />
        </div>
        <aside className="research-notebook">
          <div className="notebook-label"><span>RESEARCH SCOPE</span><BookOpen size={17} /></div>
          <h2>Defined scope.<br />Deeper clarity.</h2>
          <p>The agent follows the evidence. You stay in charge of the question.</p>
          <ol className="method-list">
            <li><span>1</span><div><strong>Make a plan</strong><p>Break your question into focused searches.</p></div></li>
            <li><span>2</span><div><strong>Read & compare</strong><p>Collect sources, find connections, flag limitations.</p></div></li>
            <li><span>3</span><div><strong>Bring it together</strong><p>A structured report with traceable references.</p></div></li>
          </ol>
          <div className="scope-summary"><div><span>Search queries</span><strong>Up to {selected.queries}</strong></div><div><span>Web sources</span><strong>Up to {selected.sources}</strong></div><div><span>Your documents</span><strong>{session?.documents.length || 0} / 5 PDFs</strong></div></div>
          <div className="notebook-footnote"><FileText size={15} /><p>Keep exploring after the report.<br />Ask follow-up questions in context.</p></div>
        </aside>
      </div>
      {session?.documents.length > 0 && <section className="pdf-workspace"><DocumentEvidence documents={session.documents} /><Chat key={session.id} session={session} onUpdate={setSession} onBusyChange={setChatting} disabled={busy || uploading || removing} /></section>}
      <section className="starting-points"><div className="explore-heading"><h2>A few places to begin</h2><span>Pick a question and make it yours <ArrowUpRight size={14} /></span></div><div className="example-grid">{examples.map((example, i) => <button key={example.label} disabled={locked} onClick={() => { setTopic(example.text); topicInput.current?.focus(); }}><span className="example-number">0{i + 1}</span><span>{example.label}</span><p>{example.text}</p><ArrowUpRight size={17} /></button>)}</div></section>
      {recent.length > 0 && <section className="recent-research"><div className="explore-heading"><h2>Back on your desk</h2><Link to="/history">View all research <ArrowRight size={14} /></Link></div>{recent.map((item) => <Link key={item.id} to={`/research/${item.id}`} className="recent-row"><FileText size={18} /><span>{item.topic}</span><StatusBadge status={item.status} /><time>{dateLabel(item.created_at)}</time><ArrowUpRight size={16} /></Link>)}</section>}
    </div>
  );
}

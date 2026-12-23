import { useEffect, useRef, useState } from "react";
import { NavLink, Link, Outlet, useLocation } from "react-router-dom";
import {
  Plus,
  History,
  Bookmark,
  Settings2,
  Sun,
  Moon,
  ArrowUpRight,
  Menu,
  X,
  Search,
  FileText,
} from "lucide-react";
import { Mark } from "../components/Primitives";
import { useHistory } from "../hooks/useResearch";
import { api } from "../services/api";

export default function WorkspaceLayout({ theme, setTheme }) {
  const [open, setOpen] = useState(false),
    [health, setHealth] = useState("connecting");
  const sidebar = useRef(null), mainShell = useRef(null), menu = useRef(null);
  const [mobile, setMobile] = useState(() => window.matchMedia("(max-width: 760px)").matches);
  useEffect(() => {
    const query = window.matchMedia("(max-width: 760px)");
    const resize = () => { setMobile(query.matches); setOpen(false); };
    query.addEventListener("change", resize);
    return () => query.removeEventListener("change", resize);
  }, []);
  useEffect(() => {
    sidebar.current.inert = mobile && !open;
    mainShell.current.inert = mobile && open;
    if (!mobile || !open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const controls = () => [...sidebar.current.querySelectorAll("a[href], button:not(:disabled)")];
    sidebar.current.querySelector(".drawer-close").focus();
    const handleKey = (event) => {
      if (event.key === "Escape") { event.preventDefault(); setOpen(false); }
      if (event.key === "Tab") {
        const buttons = controls(), first = buttons[0], last = buttons.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKey);
      mainShell.current.inert = false;
      menu.current.focus();
    };
  }, [mobile, open]);
  const { items } = useHistory();
  const location = useLocation();
  useEffect(() => setOpen(false), [location]);
  useEffect(() => {
    let alive = true;
    const check = () =>
      api("/health")
        .then(() => alive && setHealth("connected"))
        .catch(() => alive && setHealth("offline"));
    check();
    const timer = setInterval(check, 30000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);
  const label =
    location.pathname === "/"
      ? "New research"
      : location.pathname === "/history"
        ? "Research history"
        : location.pathname === "/saved"
          ? "Saved reports"
          : location.pathname === "/settings"
            ? "Settings"
            : "Research workspace";
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      {open && (
        <button
          className="sidebar-scrim"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside ref={sidebar} id="workspace-navigation" className={`sidebar ${open ? "open" : ""}`}
        role={mobile && open ? "dialog" : undefined} aria-modal={mobile && open ? true : undefined}
        aria-label="Workspace navigation">
        <button className="icon-button drawer-close" aria-label="Close drawer" onClick={() => setOpen(false)}><X size={20} /></button>
        <Link className="brand" to="/">
          <Mark />
          <span>
            AI Research Agent
            <span className="brand-caption">RESEARCH WORKSPACE</span>
          </span>
        </Link>
        <Link className="new-research-button" to="/">
          <Plus size={17} /> New research <ArrowUpRight className="new-arrow" size={16} />
        </Link>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          <NavLink to="/" end>
            <Search size={17} />
            New Research
          </NavLink>
          <NavLink to="/history">
            <History size={17} />
            Research History <span className="nav-count">{items.length}</span>
          </NavLink>
          <NavLink to="/saved">
            <Bookmark size={17} />
            Saved Reports
          </NavLink>
        </nav>
        <div className="recent-section">
          <div className="nav-label">RECENT RESEARCH</div>
          {items.slice(0, 5).map((item) => (
            <Link
              to={item.status === "draft" ? `/?draft=${item.id}` : `/research/${item.id}`}
              key={item.id}
              className="recent-link"
            >
              <FileText size={14} />
              <span>{item.topic || "PDF workspace"}</span>
            </Link>
          ))}
          {!items.length && (
            <p className="empty-recent">Your research will appear here.</p>
          )}
        </div>
        <div className="sidebar-bottom">
          <div className="local-note">
            <span className="local-icon">
              <LayersIcon />
            </span>
            <strong>Ask. Investigate. Understand.</strong>
            <p>A question, a trail of evidence, and a report you can trace back.</p>
            <Link to="/settings">
              Workspace settings <ArrowUpRight size={13} />
            </Link>
          </div>
          <nav>
            <NavLink to="/settings">
              <Settings2 size={17} />
              Settings
            </NavLink>
          </nav>
          <button
            className="theme-toggle"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            <span>
              {theme === "dark" ? "Light appearance" : "Dark appearance"}
            </span>
            <span className="theme-switch" />
          </button>
          <div className="profile">
            <span>RA</span>
            <div>
              <strong>Personal workspace</strong>
              <small>Single user</small>
            </div>
          </div>
        </div>
      </aside>
      <div className="main-shell" ref={mainShell}>
        <header className="topbar">
          <div>
            <button
              className="icon-button mobile-menu"
              ref={menu}
              aria-label="Open navigation"
              aria-expanded={open}
              aria-controls="workspace-navigation"
              onClick={() => setOpen(true)}
            >
              {open ? <X size={20} /> : <Menu size={20} />}
            </button>
            <span className="breadcrumb-root">Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{label}</strong>
          </div>
          <span className={`connection ${health}`}>
            <span />
            {health === "connected"
              ? "Backend connected"
              : health === "offline"
                ? "Backend unavailable"
                : "Connecting…"}
          </span>
        </header>
        <main id="main-content" tabIndex={-1}>
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>AI Research Agent</span>
          <span>Built around the evidence.</span>
        </footer>
      </div>
    </div>
  );
}
function LayersIcon() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" fill="none">
      <path
        d="M4 9l9-5 9 5-9 5-9-5zm0 5l9 5 9-5M4 19l9 5 9-5"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinejoin="round"
      />
    </svg>
  );
}

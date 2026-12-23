import { useEffect, useState } from "react";
import { Monitor, ShieldCheck, Server, FlaskConical } from "lucide-react";
import { api } from "../services/api";
import { ErrorNotice, Spinner } from "../components/Primitives";
export default function SettingsPage({ theme, setTheme, mode, setMode }) {
  const [config, setConfig] = useState(null),
    [error, setError] = useState("");
  useEffect(() => {
    api("/config")
      .then(setConfig)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <div className="page-container settings-page page-enter">
      <div className="page-kicker">WORKSPACE PREFERENCES</div>
      <h1>Workspace settings</h1>
      <p className="muted">Your preferences and connected research services.</p>
      <ErrorNotice message={error} />
      <div className="settings-grid">
      <div className="settings-card">
        <div>
          <Monitor size={20} />
          <h2>Appearance</h2>
        </div>
        <p>Choose the theme that works for you.</p>
        <div className="segmented">
          <button
            aria-pressed={theme === "dark"}
            className={theme === "dark" ? "active" : ""}
            onClick={() => setTheme("dark")}
          >
            Dark
          </button>
          <button
            aria-pressed={theme === "light"}
            className={theme === "light" ? "active" : ""}
            onClick={() => setTheme("light")}
          >
            Light
          </button>
        </div>
      </div>
      <div className="settings-card">
        <div>
          <FlaskConical size={20} />
          <h2>Default research mode</h2>
        </div>
        <p>
          Applies to new sessions. Existing sessions keep their original mode.
        </p>
        <div className="segmented">
          <button
            aria-pressed={mode === "demo"}
            className={mode === "demo" ? "active" : ""}
            onClick={() => setMode("demo")}
          >
            Offline demo
          </button>
          <button
            aria-pressed={mode === "live"}
            className={mode === "live" ? "active" : ""}
            onClick={() => setMode("live")}
          >
            Live research
          </button>
        </div>
      </div>
      <div className="settings-card">
        <div>
          <Server size={20} />
          <h2>Research services</h2>
        </div>
        {!config && !error ? (
          <Spinner />
        ) : config ? (
          <dl>
            <div>
              <dt>LLM provider</dt>
              <dd>{config.llm_provider}</dd>
            </div>
            <div>
              <dt>Model</dt>
              <dd>{config.llm_model}</dd>
            </div>
            <div>
              <dt>Tavily search key</dt>
              <dd className={config.tavily_configured ? "accent" : ""}>
                {config.tavily_configured ? "Configured" : "Not configured"}
              </dd>
            </div>
            <div>
              <dt>Hosted model key</dt>
              <dd>
                {config.hosted_key_configured
                  ? "Configured"
                  : config.llm_provider === "ollama" ? "Not required for Ollama" : "Not configured"}
              </dd>
            </div>
          </dl>
        ) : <p>Service details could not be loaded. Check the backend connection and refresh.</p>}
        <p className="settings-help">
          Configure credentials in the project's <code>.env</code> file and
          restart the backend. Keys are never sent to this browser. A configured
          key does not verify service availability.
        </p>
      </div>
      <div className="settings-card">
        <div>
          <ShieldCheck size={20} />
          <h2>Documents & privacy</h2>
        </div>
        <p>
          Research, extracted PDF text, and chat are saved in the local SQLite
          database. Live research sends queries to Tavily and selected evidence
          to your configured model. Ollama uses your configured server.
        </p>
        <p>
          Up to 5 text PDFs per session, 10 MB and 100 pages each. Scanned
          documents need OCR first.
        </p>
      </div>
      </div>
    </div>
  );
}

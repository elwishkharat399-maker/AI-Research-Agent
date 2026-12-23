import { useEffect, useState } from "react";
import { Routes, Route, useLocation, Link } from "react-router-dom";
import WorkspaceLayout from "./layouts/WorkspaceLayout";
import NewResearch from "./pages/NewResearch";
import ResearchPage from "./pages/ResearchPage";
import HistoryPage from "./pages/HistoryPage";
import SettingsPage from "./pages/SettingsPage";
export default function App() {
  const [theme, setTheme] = useState(
    () => localStorage.getItem("research-theme") === "light" ? "light" : "dark",
  );
  const [mode, setMode] = useState(
    () => localStorage.getItem("research-mode") === "live" ? "live" : "demo",
  );
  const location = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("research-theme", theme);
  }, [theme]);
  useEffect(() => {
    localStorage.setItem("research-mode", mode);
  }, [mode]);
  return (
    <Routes>
      <Route element={<WorkspaceLayout theme={theme} setTheme={setTheme} />}>
        <Route
          path="/"
          element={
            <NewResearch key={location.key} mode={mode} setMode={setMode} />
          }
        />
        <Route path="/research/:id" element={<ResearchPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/saved" element={<HistoryPage saved />} />
        <Route
          path="/settings"
          element={
            <SettingsPage
              theme={theme}
              setTheme={setTheme}
              mode={mode}
              setMode={setMode}
            />
          }
        />
        <Route
          path="*"
          element={
            <div className="page-container">
              <h1>Page not found</h1>
              <Link to="/">Return to your workspace</Link>
            </div>
          }
        />
      </Route>
    </Routes>
  );
}

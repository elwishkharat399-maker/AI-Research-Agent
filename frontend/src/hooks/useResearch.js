import { useEffect, useState, useCallback } from "react";
import { api } from "../services/api";

export function useResearch(id) {
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let alive = true,
      timer;
    setSession(null);
    setError("");
    async function poll() {
      try {
        const data = await api(`/research/${id}`);
        if (!alive) return;
        setSession(data);
        setError("");
        if (["queued", "running"].includes(data.status))
          timer = setTimeout(poll, 900);
      } catch (e) {
        if (alive) setError(e.message);
      }
    }
    poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, retry]);
  return {
    session,
    setSession,
    error,
    retry: useCallback(() => setRetry((n) => n + 1), []),
  };
}

export function useHistory(saved = false) {
  const [items, setItems] = useState([]),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true);
  useEffect(() => {
    let alive = true;
    setItems([]);
    setLoading(true);
    setError("");
    async function load() {
      try {
        const data = await api(`/research?saved=${saved}`);
        if (alive) {
          setItems(data);
          setError("");
        }
      } catch (e) {
        if (alive) setError(e.message);
      } finally {
        if (alive) setLoading(false);
      }
    }
    load();
    window.addEventListener("research-changed", load);
    return () => {
      alive = false;
      window.removeEventListener("research-changed", load);
    };
  }, [saved]);
  return { items, error, loading };
}

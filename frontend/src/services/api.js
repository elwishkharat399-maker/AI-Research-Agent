const BASE = import.meta.env?.VITE_API_BASE_URL || "";
async function request(path, options, read) {
  const { timeoutMs = path === "/chat" ? 960000 : path === "/upload" ? 60000 : 15000, signal, ...fetchOptions } = options;
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted) cancel();
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => { timedOut = true; cancel(); }, timeoutMs);
  try {
    const response = await fetch(`${BASE}/api${path}`, {
      ...fetchOptions,
      signal: controller.signal,
      headers: fetchOptions.body instanceof FormData
        ? fetchOptions.headers
        : { "Content-Type": "application/json", ...fetchOptions.headers },
    });
    if (!response.ok) {
      let payload;
      try {
        payload = await response.json();
      } catch {
        /* response may be plain text */
      }
      const detail = payload?.detail;
      const error = new Error(
        Array.isArray(detail)
          ? detail.map((e) => e.msg).join(" ")
          : typeof detail === "string" ? detail : `Request failed (${response.status}).`,
      );
      if (payload?.diagnostics) error.diagnostics = payload.diagnostics;
      throw error;
    }
    return await read(response);
  } catch (error) {
    if (controller.signal.aborted) {
      throw new Error(timedOut
        ? "Request timed out. Check the backend connection. Research may continue; review its status in History."
        : "Request was cancelled.");
    }
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
export const api = (path, options = {}) => request(path, options, (response) => response.json());
export const post = (path, body, options = {}) =>
  api(path, { ...options, method: "POST", body: JSON.stringify(body) });
export const notifyChange = () =>
  window.dispatchEvent(new Event("research-changed"));
export async function downloadReport(id, format) {
  const blob = await request(`/research/${id}/report?format=${format}`, {}, (response) => response.blob());
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download =
    format === "json" ? "research-session.json" : "research-report.md";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

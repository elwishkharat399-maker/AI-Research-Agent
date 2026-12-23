import test from "node:test";
import assert from "node:assert/strict";
import { api, post, downloadReport } from "./api.js";

test("JSON requests preserve method, body and headers", async (t) => {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/research");
    assert.equal(options.method, "POST");
    assert.equal(options.headers["Content-Type"], "application/json");
    assert.deepEqual(JSON.parse(options.body), { depth: "comprehensive" });
    return new Response(JSON.stringify({ status: "queued" }), { status: 202 });
  });
  assert.deepEqual(await post("/research", { depth: "comprehensive" }), { status: "queued" });
});

test("multipart upload preserves browser-generated content type", async (t) => {
  const body = new FormData();
  body.append("session_id", "fixture");
  t.mock.method(globalThis, "fetch", async (_, options) => {
    assert.equal(options.body, body);
    assert.equal(options.headers, undefined);
    return new Response("{}");
  });
  await api("/upload", { method: "POST", body });
});

test("validation errors are readable", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ detail: [{ msg: "Invalid research depth" }] }), { status: 422 }));
  await assert.rejects(post("/research", {}), /Invalid research depth/);
});

test("non-JSON server failures preserve HTTP status", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("Gateway unavailable", { status: 503 }));
  await assert.rejects(api("/health"), /503/);
});

test("timeout aborts the request and provides a recovery message", async (t) => {
  t.mock.method(globalThis, "fetch", (_, options) => new Promise((_, reject) => {
    options.signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
  }));
  await assert.rejects(api("/research/fixture", { timeoutMs: 5 }), /timed out.*History/);
});

test("caller cancellation is forwarded", async (t) => {
  const controller = new AbortController();
  t.mock.method(globalThis, "fetch", (_, options) => new Promise((_, reject) => {
    options.signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
  }));
  const pending = api("/health", { signal: controller.signal });
  controller.abort();
  await assert.rejects(pending, /cancelled/);
});

test("failed reports cannot create download blobs", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ detail: "The report is not ready yet." }), { status: 409 }));
  t.mock.method(URL, "createObjectURL", () => assert.fail("An invalid report must not download"));
  await assert.rejects(downloadReport("failed", "markdown"), /not ready/);
});

test("chat rejection retains retrieval diagnostics and readable validation error", async (t) => {
  const diagnostics = {decision: "grounding_rejected", resolved_source_ids: ["S7"]};
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({detail: "Unsupported quotation.", diagnostics}), {status:400}));
  await assert.rejects(post("/chat", {session_id:"fixture", question:"Quote [S7]"}), error => {
    assert.equal(error.message, "Unsupported quotation.");
    assert.deepEqual(error.diagnostics, diagnostics);
    return true;
  });
});

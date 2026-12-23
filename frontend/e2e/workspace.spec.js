import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";

test("connected demo: report, real events, chat, exports, saved history and themes", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(page.getByText("Backend connected")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Follow a question/ }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/workspace-desktop.png",
    fullPage: true,
    animations: "disabled",
  });
  await page
    .getByRole("textbox", { name: "Research question" })
    .fill("How can research agents compare evidence?");
  await page
    .getByRole("button", { name: "Start Research", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Executive summary", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".source-card")).toHaveCount(2);
  await page.getByRole("navigation", { name: "Report sections" }).getByRole("link", { name: "Limitations", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Limitations", exact: true })).toBeInViewport();
  await page.getByRole("tab", { name: "Agent activity" }).click();
  await expect(
    page.getByText("Research plan ready.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Source analysis", exact: true }),
  ).toBeVisible();
  await page.getByRole("tab", { name: "Research report" }).click();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Agent activity" })).toBeFocused();
  await expect(page.getByRole("tabpanel")).toHaveAttribute("aria-labelledby", "activity-tab");
  await page.keyboard.press("Home");
  await expect(page.getByRole("tab", { name: "Research report" })).toBeFocused();
  await page
    .getByRole("textbox", { name: "Follow-up question" })
    .fill("What are the limitations?");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.locator(".chat-message.assistant")).toBeVisible();
  await expect(page.locator(".chat-message.assistant")).toContainText(
    "OFFLINE DEMO",
  );
  await page.getByRole("button", { name: "Save report", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Saved", exact: true }),
  ).toBeVisible();
  const download = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Download Markdown", exact: true })
    .click();
  expect((await download).suggestedFilename()).toBe("research-report.md");
  const jsonDownload = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Download JSON", exact: true })
    .click();
  expect((await jsonDownload).suggestedFilename()).toBe(
    "research-session.json",
  );
  await page.screenshot({
    path: "test-results/research-results.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("tab", { name: "Agent activity" }).click();
  await page.evaluate(() => { window.print = () => { window.__printRequested = true; }; });
  await page.getByRole("button", { name: "Print or save as PDF", exact: true }).click();
  await expect(page.getByRole("tab", { name: "Research report" })).toHaveAttribute("aria-selected", "true");
  expect(await page.evaluate(() => window.__printRequested)).toBeTruthy();
  const printed = await page.pdf({ format: "A4", printBackground: true });
  writeFileSync("test-results/demo-report.pdf", printed);
  const printedText = execFileSync(process.env.PYTHON || "python", ["-c", "import pymupdf as fitz,sys; d=fitz.open(stream=sys.stdin.buffer.read(),filetype='pdf'); print(''.join(p.get_text() for p in d))"], {input: printed}).toString();
  expect(printedText).toContain("Executive summary");
  expect(printedText).toContain("References");
  expect(printedText).not.toContain("Continue the conversation");
  await page.reload();
  await expect(page.locator(".chat-message.assistant")).toBeVisible();
  await page.getByRole("link", { name: "Saved Reports", exact: true }).click();
  await expect(
    page
      .getByRole("heading", {
        name: "How can research agents compare evidence?",
        exact: true,
      })
      .first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "Light appearance" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Dark appearance" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator(".history-card").first()).toHaveCSS("background-color", "rgb(25, 27, 33)");
  await page.screenshot({ path: "test-results/library-dark.png", fullPage: true, animations: "disabled" });
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Research services" }),
  ).toBeVisible();
  await page.screenshot({ path: "test-results/settings-desktop.png", fullPage: true, animations: "disabled" });
  expect(errors).toEqual([]);
});

for (const [label, depth] of [["Deep", "deep"], ["Very Deep", "comprehensive"]]) {
  test(`${label} selection reaches the backend and generates a downloadable report`, async ({ page }) => {
    let submitted;
    await page.route("**/api/research", async (route) => {
      if (route.request().method() === "POST") submitted = route.request().postDataJSON();
      await route.continue();
    });
    await page.goto("/");
    await page.getByRole("button", { name: new RegExp(`^${label}`) }).click();
    await page.getByRole("textbox", { name: "Research question" }).fill("Compare evidence and uncertainty");
    await page.getByRole("button", { name: "Start Research", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Executive summary", exact: true })).toBeVisible();
    expect(submitted.depth).toBe(depth);
    const session = await (await page.request.get(`/api/research/${submitted.session_id}`)).json();
    expect(session.status).toBe("completed");
    expect(session.depth).toBe(depth);
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download Markdown", exact: true }).click();
    expect((await download).suggestedFilename()).toBe("research-report.md");
    await expect(page.getByText(`${label.toUpperCase()} RESEARCH`, { exact: false })).toBeVisible();
  });
}

test("failed context recovery stops loading and never exposes report downloads", async ({ page }) => {
  await page.route("**/api/research", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    const body = route.request().postDataJSON();
    const data = await (await page.request.get(`/api/research/${body.session_id}`)).json();
    let polls = 0;
    await page.route(`**/api/research/${body.session_id}`, (statusRoute) => {
      polls += 1;
      return statusRoute.fulfill({ json: { ...data, topic: body.topic, depth: body.depth,
        status: polls < 2 ? "running" : "failed", result: null,
        error: polls < 2 ? null : "The provider still rejects the context after two budget reductions.",
        events: [{ stage: "Report", detail: "Generating the report." },
                 { stage: "Context", detail: "Reducing excerpts while preserving Very Deep source coverage." }],
      } });
    });
    await route.fulfill({ status: 202, json: { ...data, status: "queued" } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: /^Very Deep/ }).click();
  await page.getByRole("textbox", { name: "Research question" }).fill("Context failure fixture");
  await page.getByRole("button", { name: "Start Research", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Research stopped", exact: true })).toBeVisible();
  await expect(page.getByText("The provider still rejects the context after two budget reductions.", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Executive summary", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Download Markdown|Download JSON|Print or save as PDF|Save report/ })).toHaveCount(0);
  await expect(page.locator(".progress-step .spin")).toHaveCount(0);
});

test("rejected start request restores controls without a fake result", async ({ page }) => {
  await page.route("**/api/research", (route) => route.request().method() === "POST"
    ? route.fulfill({ status: 400, json: { detail: "Research configuration needs attention." } })
    : route.continue());
  await page.goto("/");
  await page.getByRole("textbox", { name: "Research question" }).fill("Rejected request fixture");
  await page.getByRole("button", { name: "Start Research", exact: true }).click();
  await expect(page.getByText("Research configuration needs attention.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Start Research", exact: true })).toBeEnabled();
  await expect(page.getByRole("heading", { name: "Executive summary", exact: true })).toHaveCount(0);
});

test("PDF comparison export preserves sections, tables, citations and long URLs", async ({ page }) => {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  await page.route(`**/api/research/${fixture.id}`, (route) => route.fulfill({ json: fixture }));
  await page.goto(`/research/${fixture.id}`);
  await expect(page.getByRole("heading", { name: "Executive summary", exact: true })).toBeVisible();
  await expect(page.locator(".report-paper table")).toBeVisible();
  for (const source of fixture.result.sources) {
    await expect(page.locator(".report-paper a").filter({hasText: source.location})).toHaveAttribute("href", source.location);
  }
  for (const theme of ["dark", "light"]) {
  await page.evaluate(value => { document.documentElement.dataset.theme = value; }, theme);
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".page-enter")).toHaveCSS("animation-name", "none");
  await expect(page.locator(".page-enter")).toHaveCSS("opacity", "1");
  await expect(page.locator(".report-paper th").first()).toHaveCSS("background-color", "rgb(242, 242, 242)");
  const pdf = await page.pdf({ format: "A4", printBackground: true });
  writeFileSync(`test-results/comparison-report-${theme}.pdf`, pdf);
  const inspection = JSON.parse(execFileSync(process.env.PYTHON || "python", ["-c",
    "import pymupdf as fitz,json,sys; d=fitz.open(stream=sys.stdin.buffer.read(),filetype='pdf'); print(json.dumps({'pages':len(d),'text':''.join(p.get_text() for p in d),'uris':[l['uri'] for p in d for l in p.get_links() if 'uri' in l],'bounds':all(0<=b[0]<b[2]<=p.rect.width+1 and 0<=b[1]<b[3]<=p.rect.height+1 for p in d for b in p.get_text('blocks'))}))"
  ], { input: pdf }).toString());
  expect(inspection.pages).toBeGreaterThan(0);
  expect(inspection.bounds).toBeTruthy();
  const sections = ["Executive summary", "Research approach", "Key findings", "Comparison and discussion", "Limitations", "Conclusion", "References"];
  let previous = -1;
  for (const section of sections) {
    expect(inspection.text.indexOf(section)).toBeGreaterThan(previous);
    previous = inspection.text.indexOf(section);
  }
  expect(inspection.text).toContain("Generalization uncertain");
  expect(inspection.text).toContain("Limited evidence");
  for (const source of fixture.result.sources) {
    expect(inspection.text).toContain(source.id);
    expect(inspection.text.replace(/\s/g, "")).toContain(source.location);
    expect(inspection.uris).toContain(source.location);
  }
  expect(inspection.text).not.toContain("Continue the conversation");
  }
});

test("upload PDF and ask grounded document question", async ({ page }) => {
  const pdf = execFileSync(process.env.PYTHON || "python", [
    "-c",
    "import pymupdf as fitz,sys; d=fitz.open(); p=d.new_page(); p.insert_text((72,72),'Solar panels convert sunlight into electricity.'); sys.stdout.buffer.write(d.tobytes())",
  ]);
  await page.goto("/");
  await page
    .getByLabel("Upload PDFs")
    .setInputFiles({
      name: "solar.pdf",
      mimeType: "application/pdf",
      buffer: pdf,
    });
  await expect(page.getByText("1 indexed pages")).toBeVisible();
  await page
    .getByRole("textbox", { name: "Follow-up question" })
    .fill("What do solar panels do?");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.locator(".chat-message.assistant")).toContainText(
    "sunlight",
  );
  await page
    .getByRole("textbox", { name: "Research question" })
    .fill("Solar energy applications");
  await page
    .getByRole("button", { name: "Start Research", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Executive summary", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".source-card")).toHaveCount(3);
  await expect(page.getByText("1 indexed pages")).toBeVisible();
});

test("mobile workspace and navigation have no horizontal overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Follow a question/ }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/workspace-mobile.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Saved Reports", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Saved reports", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
});


test("responsive results and tablet workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("textbox", {name:"Research question"}).fill("Evidence quality in research");
  await page.getByRole("button", {name:"Start Research",exact:true}).click();
  await expect(page.getByRole("heading", {name:"Executive summary",exact:true})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.screenshot({path:"test-results/results-mobile.png",fullPage:true,animations:"disabled"});
  await page.setViewportSize({width:820,height:1180});
  await page.goto("/");
  await expect(page.getByRole("heading", {name:/Follow a question/})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test("PDF draft can be resumed, edited, and used for research", async ({ page }) => {
  const pdf = execFileSync(process.env.PYTHON || "python", ["-c", "import pymupdf as fitz,sys; d=fitz.open(); d.new_page().insert_text((72,72),'Wind turbines convert moving air into electricity.'); sys.stdout.buffer.write(d.tobytes())"]);
  await page.goto("/");
  await page.getByLabel("Upload PDFs").setInputFiles({ name: "wind-draft.pdf", mimeType: "application/pdf", buffer: pdf });
  await expect(page.getByText("1 indexed pages")).toBeVisible();
  await page.getByRole("link", { name: /Research History/ }).click();
  await page.getByRole("button", { name: "PDF drafts", exact: true }).click();
  await page.locator(".history-card").filter({ hasText: "PDF workspace" }).first().click();
  await expect(page.getByText("1 indexed pages")).toBeVisible();
  await page.getByRole("button", { name: "Remove wind-draft.pdf", exact: true }).click();
  await expect(page.getByText("1 indexed pages")).toHaveCount(0);
  await page.getByLabel("Upload PDFs").setInputFiles({ name: "wind-revised.pdf", mimeType: "application/pdf", buffer: pdf });
  await expect(page.getByText("1 indexed pages")).toBeVisible();
  await page.getByRole("textbox", { name: "Research question" }).fill("Wind energy research");
  await page.getByRole("button", { name: "Start Research", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Executive summary", exact: true })).toBeVisible();
  await expect(page.locator(".source-card")).toHaveCount(3);
});

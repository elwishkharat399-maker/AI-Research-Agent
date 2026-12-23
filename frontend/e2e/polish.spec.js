import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";

test("evidence provenance and semantic review limits survive report rendering and print", async ({ page }) => {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({ json: fixture }));
  await page.goto(`/research/${fixture.id}`);
  await expect(page.getByRole("note")).toContainText("semantic support, which has not been assessed");
  await expect(page.locator(".source-card").first()).toContainText("Provider-extracted page text");
  await expect(page.getByRole("heading", { name: "Evidence audit", exact: true })).toBeVisible();
  await page.setViewportSize({width: 320, height: 900});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("note")).toBeVisible();
  const pdf = await page.pdf({ path: "test-results/evidence-audit.pdf", format: "A4", printBackground: true });
  const printed = execFileSync(process.env.PYTHON || "python", ["-c", "import pymupdf,sys; d=pymupdf.open(stream=sys.stdin.buffer.read(),filetype='pdf'); print(''.join(p.get_text() for p in d))"], {input: pdf}).toString();
  expect(printed).toContain("Evidence audit");
  expect(printed).toContain("semantic support");
  expect(printed).toContain("References");
  expect(printed).toContain("S1");
  expect(printed).toContain("S2");
});

test("legacy saved reports expose audit limits without inventing provenance", async ({ page }) => {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  delete fixture.result.evidence_review;
  fixture.result.sources.forEach(s => delete s.provenance);
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({ json: fixture }));
  await page.goto(`/research/${fixture.id}`);
  await expect(page.getByRole("note")).toContainText("predates the evidence audit");
  await expect(page.locator(".source-card").first()).toContainText("Collection provenance not recorded");
});

test("generated report images cannot automatically contact a third party", async ({ page }) => {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  fixture.result.report += "\n\n![Untrusted image](https://tracking.example/pixel?private=report)";
  let requests = 0;
  await page.route("https://tracking.example/**", route => { requests++; return route.fulfill({ status: 200, body: "image" }); });
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({ json: fixture }));
  await page.goto(`/research/${fixture.id}`);
  await expect(page.locator(".report-paper")).toContainText("Executive summary");
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  expect(requests).toBe(0);
  await expect(page.locator(".report-paper img")).toHaveCount(0);
  await expect(page.getByRole("link", {name: "Untrusted image (external image)"})).toHaveAttribute("rel", "noopener noreferrer");
});

test("mobile drawer traps focus, restores it with Escape, and hides closed navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(await page.locator(".sidebar").evaluate(el => el.inert)).toBeTruthy();
  const menu = page.getByRole("button", { name: "Open navigation" });
  await menu.click();
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByRole("dialog", { name: "Workspace navigation" })).toBeVisible();
  const close = page.getByRole("button", { name: "Close drawer" });
  await expect(close).toBeFocused();
  expect(await page.locator(".main-shell").evaluate(el => el.inert)).toBeTruthy();
  await page.keyboard.press("Shift+Tab");
  await expect(page.getByRole("button", { name: "Light appearance" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(close).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  expect(await page.locator(".main-shell").evaluate(el => el.inert)).toBeFalsy();
});

test("citations focus evidence while escaped PDF bibliography markers stay literal", async ({ page }) => {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  fixture.result.report += "\n\nLiteral document bibliography: \\[S99].";
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({ json: fixture }));
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(`/research/${fixture.id}`);
  await expect(page.locator(".report-paper")).toContainText("[S99]");
  await expect(page.locator('a[href="#source-S99"]')).toHaveCount(0);
  await page.locator('.report-paper a[href="#source-S1"]').first().click();
  await expect(page.locator("#source-S1")).toBeFocused();
  await expect(page.locator("#source-S1")).toBeInViewport();
  expect(await page.locator(".page-enter").evaluate(el => getComputedStyle(el).animationName)).toBe("none");
});

test("new research, history, saved reports and settings fit phones and tablets", async ({ page }) => {
  for (const width of [320, 768]) {
    await page.setViewportSize({ width, height: 1000 });
    for (const path of ["/", "/history", "/saved", "/settings"]) {
      await page.goto(path);
      await expect(page.locator("main h1")).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
      await page.screenshot({path: `test-results/layout-${width}-${path.slice(1) || "new"}.png`, fullPage:true, animations:"disabled"});
    }
  }
});

test("switching PDF sessions ignores a delayed response from the previous source registry", async ({ page }) => {
  const session = (id) => ({ id, topic:`${id} PDF session`, status:"draft", mode:"demo", depth:"deep", created_at:new Date().toISOString(),
    documents:[{id:"doc",name:"test.pdf",indexed_pages:1,pages:[{location:"test.pdf page 1",excerpt:"Evidence"}]}], chat:[], events:[], result:null, saved:false });
  for (const id of ["first", "second"]) {
    await page.route(`**/api/research/${id}`, route => route.fulfill({json:session(id)}));
  }
  await page.route("**/api/research?saved=false", route => route.fulfill({json:[{...session("second"),status:"completed"}]}));
  let release, firstRequested;
  const held = new Promise(resolve => { release = resolve; });
  const started = new Promise(resolve => { firstRequested = resolve; });
  await page.route("**/api/research/first/sources", async route => {
    firstRequested(); await held;
    await route.fulfill({json:[{id:"S1",title:"Private first session",kind:"pdf",location:"first.pdf page 1",text:"First session evidence."}]});
  });
  await page.route("**/api/research/second/sources", route => route.fulfill({json:[{id:"S1",title:"Correct second session",kind:"pdf",location:"second.pdf page 1",text:"Second session evidence."}]}));
  await page.goto("/research/first");
  await started;
  await page.locator(".recent-link").filter({hasText:"second PDF session"}).click();
  await expect(page.locator(".source-card")).toContainText("Correct second session");
  const delayed = page.waitForResponse(response => response.url().endsWith('/research/first/sources'));
  release();
  await delayed;
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await expect(page.locator(".source-card")).not.toContainText("Private first session");
});

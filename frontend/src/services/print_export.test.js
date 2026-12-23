import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { reportSections } from "../lib/utils.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const stylesCss = fs.readFileSync(path.resolve(__dirname, "../styles.css"), "utf-8");

test("reportSections extracts ordered headings and identifiers", () => {
  const sample = "## Executive summary\nBody\n\n## References\n[S1] Source A";
  const sections = reportSections(sample);
  assert.equal(sections.length, 2);
  assert.equal(sections[0].title, "Executive summary");
  assert.equal(sections[0].id, "section-1");
  assert.equal(sections[1].title, "References");
  assert.equal(sections[1].id, "section-4");
});

test("reportSections strips markdown markup from section titles", () => {
  const sample = "## **Formatted** `Heading`\nContent";
  const sections = reportSections(sample);
  assert.equal(sections.length, 1);
  assert.equal(sections[0].title, "Formatted Heading");
  assert.equal(sections[0].id, "section-1");
});

test("citation marker transformation converts citations while preserving escaped markers", () => {
  const input = "Finding [S1] and [S2] supported. Document citation \\[S99\\] remains literal.";
  const transformed = input.replace(/(?<!\\)\[(S\d+)\](?!\()/g, "[$1](#source-$1)");
  assert.equal(
    transformed,
    "Finding [S1](#source-S1) and [S2](#source-S2) supported. Document citation \\[S99\\] remains literal."
  );
  assert.ok(!transformed.includes("#source-S99"), "Escaped marker must not generate citation link");
});

test("reference item detection identifies reference definitions from prose paragraphs", () => {
  const isReferenceParagraph = (line) => {
    const match = line.match(/^\[(S\d+)\]\s+(.*?)\s+—\s+(.*)$/);
    return Boolean(match);
  };
  assert.ok(isReferenceParagraph("[S1] Controlled study A — https://evidence.example/study-a"));
  assert.ok(isReferenceParagraph("[S2] Study B — https://evidence.example/b"));
  // Regular prose starting with a citation should NOT be classified as reference item
  assert.ok(!isReferenceParagraph("[S1] found that solar power grew by 40% in 2024."));
  assert.ok(!isReferenceParagraph("General findings without citations."));
});

test("styles.css print stylesheet retains report metadata and avoids table breaks", () => {
  const printBlock = stylesCss.split("@media print")[1]?.split("@media screen")[0] || "";
  assert.ok(printBlock.length > 0, "@media print block must exist");

  // .report-metadata must NOT be hidden in print
  assert.ok(!printBlock.includes(".skip-link, .report-metadata"), ".report-metadata must not be hidden in print");

  // .report-metadata must be explicitly styled for print
  assert.match(printBlock, /\.report-metadata\s*\{[^}]*display:\s*flex\s*!important/);

  // Table pagination must avoid inside break
  assert.match(printBlock, /\.markdown table\s*\{[^}]*break-inside:\s*avoid/);
  assert.match(printBlock, /\.markdown tr\s*\{[^}]*break-inside:\s*avoid/);

  // URL wrapping
  assert.match(printBlock, /\.markdown a\s*\{[^}]*word-break:\s*break-all/);

  // Reference items pagination
  assert.match(printBlock, /\.reference-item\s*\{[^}]*break-inside:\s*avoid/);
});

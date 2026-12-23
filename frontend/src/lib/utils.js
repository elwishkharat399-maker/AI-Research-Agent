export const domainOf = (source) => {
  if (source.kind === "pdf") return "Uploaded PDF";
  try {
    return new URL(source.location).hostname.replace(/^www\./, "");
  } catch {
    return "Web source";
  }
};
export const dateLabel = (value) =>
  new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
export const isRunning = (session) =>
  ["queued", "running"].includes(session?.status);
export const depthLabel = (depth) =>
  ({ quick: "Quick", deep: "Deep", comprehensive: "Very Deep" })[depth] || depth;
export function reportSections(text = "") {
  return text.split("\n").flatMap((line, index) => /^##\s+/.test(line) ? [{ title: line.replace(/^##\s+/, "").replace(/[*_`]/g, ""), id: `section-${index + 1}` }] : []);
}

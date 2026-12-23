import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useIsPrint } from "../hooks/useIsPrint";

export { reportSections } from "../lib/utils";

export default function Markdown({ children = "" }) {
  const isPrint = useIsPrint();
  const text = children.replace(/(?<!\\)\[(S\d+)\](?!\()/g, "[$1](#source-$1)");
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // Model-generated images must not silently send a user's data to a
          // remote host. Let the reader explicitly choose to open safe links.
          img: ({ src, alt }) => /^https?:\/\//i.test(src || "")
            ? <a href={src} target="_blank" rel="noopener noreferrer">{alt || "Image"} (external image)</a>
            : <span>{alt || "Image"} (image unavailable)</span>,
          h2: ({ node, children }) => <h2 id={`section-${node.position.start.line}`}>{children}</h2>,
          p: ({ node, children: pChildren }) => {
            const firstChild = node.children?.[0];
            if (
              firstChild?.type === "element" &&
              firstChild.tagName === "a" &&
              firstChild.properties?.href?.startsWith?.("#source-")
            ) {
              const secondChild = node.children?.[1];
              const isReference =
                secondChild?.type === "text" &&
                secondChild.value?.includes(" — ");
              if (isReference) {
                const sid = firstChild.properties.href.slice(8);
                return (
                  <p
                    id={isPrint ? `source-${sid}` : `ref-${sid}`}
                    className="reference-item"
                    tabIndex={-1}
                  >
                    {pChildren}
                  </p>
                );
              }
            }
            return <p>{pChildren}</p>;
          },
          a: ({ href, children }) =>
            href?.startsWith("#source-") ? (
              <a
                className="citation"
                href={href}
                aria-label={`View source ${href.slice(8)}`}
                onClick={(event) => {
                  const target =
                    document.getElementById(href.slice(1)) ||
                    document.getElementById(`ref-${href.slice(8)}`);
                  if (!target) return;
                  event.preventDefault();
                  target.scrollIntoView({
                    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
                      ? "auto"
                      : "smooth",
                    block: "center",
                  });
                  target.focus({ preventScroll: true });
                }}
              >
                {children}
              </a>
            ) : (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            ),
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}

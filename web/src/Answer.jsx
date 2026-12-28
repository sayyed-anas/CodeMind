import React from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Work on Markdown text nodes only. Code, literal array indexes and links
// must never become interactive source references.
function sourceLinks({ count }) {
  return (root) => {
    function visit(node) {
      if (
        !node.children ||
        ["code", "inlineCode", "link", "linkReference", "html"].includes(
          node.type,
        )
      )
        return;
      node.children = node.children.flatMap((child) => {
        if (child.type !== "text") {
          visit(child);
          return [child];
        }
        const parts = [];
        const pattern = /(?<![\w!\\])\[(\d{1,8})\](?!\s*\()/g;
        let last = 0;
        for (const match of child.value.matchAll(pattern)) {
          const id = Number(match[1]);
          if (id < 1 || id > count) continue;
          const prefix = child.value.slice(last, match.index);
          if (prefix) parts.push({ type: "text", value: prefix });
          parts.push({
            type: "citation",
            data: { hName: "cm-source", hProperties: { sourceid: String(id) } },
            children: [{ type: "text", value: String(id) }],
          });
          last = match.index + match[0].length;
        }
        if (!last) return [child];
        if (last < child.value.length)
          parts.push({ type: "text", value: child.value.slice(last) });
        return parts;
      });
    }
    visit(root);
  };
}

export default function Answer({ text, sources, open }) {
  return (
    <div className="md">
      <Markdown
        skipHtml
        remarkPlugins={[
          [remarkGfm, { singleTilde: false }],
          [sourceLinks, { count: sources.length }],
        ]}
        components={{
          img: () => null,
          a: ({ children }) => <span>{children}</span>,
          table: ({ children }) => (
            <div
              className="answer-grid"
              tabIndex={0}
              role="region"
              aria-label="Answer table"
            >
              <table>{children}</table>
            </div>
          ),
          "cm-source": ({ sourceid }) => {
            const s = sources[Number(sourceid) - 1];
            if (!s) return null;
            const location =
              s.path +
              " · " +
              (s.start === s.end
                ? "line " + s.start
                : "lines " + s.start + "–" + s.end);
            return (
              <button
                type="button"
                className="inline-ref"
                aria-label={"Open source " + sourceid + ", " + location}
                title={location}
                onClick={() => open(s)}
              >
                {sourceid}
              </button>
            );
          },
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}

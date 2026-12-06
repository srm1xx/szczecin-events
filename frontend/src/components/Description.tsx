import { Fragment, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { DescriptionBlock } from "../api/client";

const COLLAPSED_CHARS = 900;
const LINK_RE = /(https?:\/\/[^\s<>()]+|www\.[^\s<>()]+|[\w.+-]+@[\w-]+\.[\w.-]+)/g;

function linkify(text: string): ReactNode {
  const parts = text.split(LINK_RE);
  return parts.map((part, index) => {
    if (index % 2 === 0) return <Fragment key={index}>{part}</Fragment>;
    const clean = part.replace(/[.,;:]+$/, "");
    const tail = part.slice(clean.length);
    const href = clean.includes("@") && !clean.startsWith("http")
      ? `mailto:${clean}`
      : clean.startsWith("http") ? clean : `https://${clean}`;
    return (
      <Fragment key={index}>
        <a href={href} target="_blank" rel="noreferrer">
          {clean}
        </a>
        {tail}
      </Fragment>
    );
  });
}

function blockLength(block: DescriptionBlock) {
  return (block.text?.length ?? 0) + block.items.reduce((sum, item) => sum + item.length, 0);
}

/** How many leading blocks fit in the collapsed view; always at least the first one. */
function visibleCount(blocks: DescriptionBlock[]) {
  let total = 0;
  for (let i = 0; i < blocks.length; i++) {
    total += blockLength(blocks[i]);
    if (total > COLLAPSED_CHARS && i > 0) return Math.max(1, blocks[i - 1].type === "heading" ? i - 1 : i);
  }
  return blocks.length;
}

function Block({ block }: { block: DescriptionBlock }) {
  switch (block.type) {
    case "heading":
      return <h3>{block.text}</h3>;
    case "list":
      return (
        <ul>
          {block.items.map((item, index) => (
            <li key={index}>{linkify(item)}</li>
          ))}
        </ul>
      );
    case "note":
      return <p className="note">{block.text}</p>;
    default:
      return <p>{linkify(block.text ?? "")}</p>;
  }
}

export function Description({ blocks, lang }: { blocks: DescriptionBlock[]; lang?: string | null }) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState(false);
  if (blocks.length === 0) return null;

  const limit = visibleCount(blocks);
  const collapsible = limit < blocks.length;
  const shown = expanded || !collapsible ? blocks : blocks.slice(0, limit);

  return (
    <div className="description" lang={lang ?? undefined}>
      <div className={collapsible && !expanded ? "description-body faded" : "description-body"}>
        {shown.map((block, index) => (
          <Block key={index} block={block} />
        ))}
      </div>
      {collapsible && (
        <button type="button" className="btn description-toggle" onClick={() => setExpanded((v) => !v)} aria-expanded={expanded}>
          {expanded ? t("event.showLess") : t("event.showMore")}
        </button>
      )}
    </div>
  );
}

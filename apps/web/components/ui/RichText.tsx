import { Fragment } from "react";

function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? <strong key={i} className="font-semibold text-text-primary">{part.slice(2, -2)}</strong> : <Fragment key={i}>{part}</Fragment>);
}

const BULLET = /^\s*[-*•]\s+/;
const NUMBER = /^\s*\d+[.)]\s+/;

/** Paragraphs, headings, lists and bold text from an answer. Anything else is shown as written; HTML is never interpreted. */
export function RichText({ text, className = "" }: { text: string; className?: string }) {
  const blocks: React.ReactNode[] = [];
  const lines = text.replace(/\r/g, "").split("\n");
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i += 1; continue; }
    const marker = BULLET.test(line) ? BULLET : NUMBER.test(line) ? NUMBER : null;
    if (marker) {
      const items: string[] = [];
      while (i < lines.length && marker.test(lines[i])) { items.push(lines[i].replace(marker, "")); i += 1; }
      const List = marker === BULLET ? "ul" : "ol";
      blocks.push(<List key={i} className={`flex flex-col gap-1.5 pl-5 ${marker === BULLET ? "list-disc" : "list-decimal"} marker:text-text-muted`}>{items.map((item, k) => <li key={k}>{inline(item)}</li>)}</List>);
      continue;
    }
    const heading = /^#{1,4}\s+(.*)$/.exec(line);
    if (heading) { blocks.push(<p key={i} className="font-display text-lg font-medium text-text-primary">{inline(heading[1])}</p>); i += 1; continue; }
    const paragraph: string[] = [line];
    i += 1;
    while (i < lines.length && lines[i].trim() && !BULLET.test(lines[i]) && !NUMBER.test(lines[i]) && !/^#{1,4}\s/.test(lines[i])) { paragraph.push(lines[i]); i += 1; }
    blocks.push(<p key={i}>{paragraph.map((part, k) => <Fragment key={k}>{k > 0 && <br />}{inline(part)}</Fragment>)}</p>);
  }
  return <div className={`flex flex-col gap-3 ${className}`}>{blocks}</div>;
}

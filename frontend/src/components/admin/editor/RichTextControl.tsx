"use client";

import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";

import { describedBy } from "@/components/forms/fields";
import { blocksText, hrefProblem, same, type Block, type FieldSpec, type Run } from "@/lib/admin/editor";
import { cn } from "@/lib/cn";

import { borderFor, controlClass, FieldShell, HrefControl } from "./controls";

/**
 * Formatted text: paragraphs, bold, italic, lists and links only. The stored
 * value is structured data, never HTML. The box is filled by creating
 * elements (no HTML strings), and only the allowed formatting is read back.
 */

/* --- value -> box --- */

function drawRuns(parent: HTMLElement, runs: Run[]) {
  for (const run of runs) {
    let node: Node = document.createTextNode(run.text);
    for (const [on, tag] of [
      [run.italic, "i"],
      [run.bold, "b"],
    ] as const) {
      if (!on) continue;
      const wrap = document.createElement(tag);
      wrap.append(node);
      node = wrap;
    }
    if (run.href) {
      const link = document.createElement("a");
      link.setAttribute("href", run.href);
      link.append(node);
      node = link;
    }
    parent.append(node);
  }
  if (!parent.textContent) parent.append(document.createElement("br"));
}

function draw(box: HTMLElement, blocks: Block[]) {
  const nodes = (blocks.length ? blocks : [{ type: "paragraph", children: [] } satisfies Block]).map((block) => {
    if (block.type === "paragraph") {
      const p = document.createElement("p");
      drawRuns(p, block.children);
      return p;
    }
    const list = document.createElement(block.ordered ? "ol" : "ul");
    for (const item of block.items) {
      const li = document.createElement("li");
      drawRuns(li, item);
      list.append(li);
    }
    return list;
  });
  box.replaceChildren(...nodes);
}

/* --- box -> value --- */

type Marks = Omit<Run, "text">;
const BLOCKS = new Set(["P", "DIV", "UL", "OL", "LI", "H1", "H2", "H3", "BLOCKQUOTE"]);

function tidy(runs: Run[]): Run[] {
  const joined: Run[] = [];
  for (const run of runs) {
    const last = joined.at(-1);
    if (last && last.bold === run.bold && last.italic === run.italic && last.href === run.href) last.text += run.text;
    else if (run.text) joined.push({ ...run });
  }
  if (joined.length) {
    joined[0].text = joined[0].text.trimStart();
    joined[joined.length - 1].text = joined[joined.length - 1].text.trimEnd();
  }
  return joined.filter((run) => run.text);
}

function readBox(box: HTMLElement): Block[] {
  const blocks: Block[] = [];
  let line: Run[] = [];
  const endLine = () => {
    const children = tidy(line);
    if (children.length) blocks.push({ type: "paragraph", children });
    line = [];
  };
  const inline = (node: Node, marks: Marks, onBreak: () => void, into: () => Run[]) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = (node.textContent ?? "").replace(/[\u00a0\n\t]/g, " ");
      if (text) into().push({ text, ...marks });
      return;
    }
    if (!(node instanceof HTMLElement)) return;
    if (node.tagName === "BR") return onBreak();
    const next: Marks = { ...marks };
    if (node.tagName === "B" || node.tagName === "STRONG") next.bold = true;
    if (node.tagName === "I" || node.tagName === "EM") next.italic = true;
    if (node.tagName === "A") next.href = node.getAttribute("href") ?? undefined;
    if (next.href === undefined) delete next.href;
    node.childNodes.forEach((child) => inline(child, next, onBreak, into));
  };
  const walk = (parent: HTMLElement) => {
    parent.childNodes.forEach((node) => {
      if (!(node instanceof HTMLElement) || !BLOCKS.has(node.tagName)) {
        return inline(node, {}, endLine, () => line);
      }
      endLine();
      if (node.tagName === "UL" || node.tagName === "OL") {
        const items = [...node.querySelectorAll("li")].map((li) => {
          const runs: Run[] = [];
          inline(li, {}, () => runs.push({ text: " " }), () => runs);
          return tidy(runs);
        });
        const filled = items.filter((item) => item.length);
        if (filled.length) blocks.push({ type: "list", ordered: node.tagName === "OL", items: filled });
      } else {
        walk(node);
        endLine();
      }
    });
  };
  walk(box);
  endLine();
  return blocks;
}

/* --- control --- */

function ToolButton({
  label,
  pressed,
  onClick,
  children,
}: {
  label: string;
  pressed?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={pressed}
      // Keep the selected text selected.
      onMouseDown={(event: MouseEvent) => event.preventDefault()}
      onClick={onClick}
      className={cn(
        "grid size-10 place-items-center rounded-lg text-sm text-navy hover:bg-navy/10",
        "focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none",
        pressed && "bg-navy/10",
      )}
    >
      {children}
    </button>
  );
}

const ListIcon = ({ ordered }: { ordered?: boolean }) => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round">
    <path d="M10 6h10M10 12h10M10 18h10" />
    {ordered ? <path d="M4 4.5h1v4M4 14h2l-2 3.5h2" strokeLinejoin="round" /> : <path d="M5 6h.01M5 12h.01M5 18h.01" strokeWidth={3} />}
  </svg>
);

const linkSpec: FieldSpec = { kind: "href", label: "Link for the selected text", required: true, help: "" };

export function RichTextControl({
  id,
  spec,
  value,
  error,
  onChange,
  onBlur,
}: {
  id: string;
  spec: FieldSpec;
  value: Block[];
  error?: string;
  onChange: (value: Block[]) => void;
  onBlur?: () => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const written = useRef<Block[] | null>(null);
  const selection = useRef<Range | null>(null);
  const [state, setState] = useState({ bold: false, italic: false, link: false });
  const [link, setLink] = useState<string | null>(null);
  const [hint, setHint] = useState("");

  // Redraw only when the value came from elsewhere; typing must not move the cursor.
  useEffect(() => {
    if (!box.current || (written.current && same(written.current, value))) return;
    draw(box.current, value);
    written.current = value;
  }, [value]);

  const emit = () => {
    if (!box.current) return;
    const next = readBox(box.current);
    if (same(next, written.current)) return;
    written.current = next;
    onChange(next);
  };
  const currentLink = () => {
    const node = window.getSelection()?.anchorNode;
    const element = node instanceof Element ? node : node?.parentElement;
    const anchor = element?.closest("a");
    return anchor && box.current?.contains(anchor) ? anchor : null;
  };
  const look = () =>
    setState({
      bold: document.queryCommandState("bold"),
      italic: document.queryCommandState("italic"),
      link: currentLink() !== null,
    });
  const run = (command: string, argument?: string) => {
    box.current?.focus();
    document.execCommand("styleWithCSS", false, "false");
    document.execCommand(command, false, argument);
    emit();
    look();
  };

  const openLink = () => {
    const anchor = currentLink();
    const chosen = window.getSelection();
    if (!chosen?.rangeCount || !box.current?.contains(chosen.anchorNode) || (chosen.isCollapsed && !anchor)) {
      setHint("Select the words first, then press the link button.");
      return;
    }
    const range = document.createRange();
    if (anchor && chosen.isCollapsed) range.selectNodeContents(anchor);
    else range.setStart(chosen.getRangeAt(0).startContainer, chosen.getRangeAt(0).startOffset);
    if (!(anchor && chosen.isCollapsed)) range.setEnd(chosen.getRangeAt(0).endContainer, chosen.getRangeAt(0).endOffset);
    selection.current = range;
    setHint("");
    setLink(anchor?.getAttribute("href") ?? "");
  };
  const finishLink = (command: "createLink" | "unlink") => {
    const chosen = window.getSelection();
    box.current?.focus();
    if (selection.current) {
      chosen?.removeAllRanges();
      chosen?.addRange(selection.current);
    }
    run(command, command === "createLink" ? (link ?? "") : undefined);
    setLink(null);
  };

  const used = [...blocksText(value).replaceAll("\n", "")].length;
  const help = hint || spec.help || "Select words, then choose bold, italic or a link. Press Enter for a new paragraph.";
  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={help} error={error} count={{ used, max: spec.maxLength ?? 5000 }}>
      <div className={cn("rounded-xl border bg-white focus-within:border-blue-bright focus-within:ring-4 focus-within:ring-blue-bright/20", borderFor(error))}>
        <div role="toolbar" aria-label={`Formatting for ${spec.label}`} className="flex flex-wrap gap-0.5 border-b border-line bg-mist/60 p-1">
          <ToolButton label="Bold" pressed={state.bold} onClick={() => run("bold")}>
            <span className="font-bold">B</span>
          </ToolButton>
          <ToolButton label="Italic" pressed={state.italic} onClick={() => run("italic")}>
            <span className="font-serif text-base italic">I</span>
          </ToolButton>
          <ToolButton label="Bulleted list" onClick={() => run("insertUnorderedList")}>
            <ListIcon />
          </ToolButton>
          <ToolButton label="Numbered list" onClick={() => run("insertOrderedList")}>
            <ListIcon ordered />
          </ToolButton>
          <ToolButton label="Add or change a link" pressed={state.link} onClick={openLink}>
            <svg aria-hidden="true" viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round">
              <path d="M10 14a4 4 0 0 0 5.7 0l3-3A4 4 0 0 0 13 5.3l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1" />
            </svg>
          </ToolButton>
        </div>
        <div
          ref={box}
          id={id}
          role="textbox"
          aria-multiline="true"
          aria-labelledby={`${id}-label`}
          aria-describedby={describedBy(id, "help", error)}
          aria-invalid={error ? true : undefined}
          contentEditable
          suppressContentEditableWarning
          tabIndex={0}
          onFocus={() => document.execCommand("defaultParagraphSeparator", false, "p")}
          onInput={emit}
          onKeyUp={look}
          onMouseUp={look}
          onBlur={onBlur}
          onKeyDown={(event) => {
            // Underline is not an allowed format.
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "u") event.preventDefault();
          }}
          onPaste={(event) => {
            event.preventDefault();
            document.execCommand("insertText", false, event.clipboardData.getData("text/plain"));
          }}
          onDrop={(event) => event.preventDefault()}
          className={cn(
            controlClass,
            "min-h-24 rounded-t-none border-0 leading-relaxed focus-visible:ring-0",
            "[&_a]:text-blue-bright [&_a]:underline [&_ol]:list-decimal [&_ol]:pl-6 [&_p+*]:mt-2 [&_ul]:list-disc [&_ul]:pl-6 [&_ol+*]:mt-2 [&_ul+*]:mt-2",
          )}
        />
      </div>
      {link !== null && (
        <div className="feedback-enter rounded-xl border border-gold/60 bg-gold/[0.07] p-4">
          <HrefControl id={`${id}-link`} spec={linkSpec} value={link} onChange={setLink} error={link ? hrefProblem(link) : undefined} />
          <div className="mt-3 flex flex-wrap gap-2 text-sm font-semibold">
            <button
              type="button"
              disabled={Boolean(hrefProblem(link))}
              onClick={() => finishLink("createLink")}
              className="min-h-10 rounded-lg bg-navy px-4 text-white hover:bg-blue-deep disabled:opacity-60"
            >
              Apply link
            </button>
            <button type="button" onClick={() => finishLink("unlink")} className="min-h-10 rounded-lg border border-line bg-white px-4 text-navy hover:bg-mist">
              Remove link
            </button>
            <button type="button" onClick={() => setLink(null)} className="min-h-10 rounded-lg px-4 text-navy hover:bg-navy/5">
              Close
            </button>
          </div>
        </div>
      )}
    </FieldShell>
  );
}

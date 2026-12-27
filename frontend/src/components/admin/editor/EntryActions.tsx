"use client";

import { useId, type ReactNode } from "react";

import { moved } from "@/lib/admin/editor";
import { cn } from "@/lib/cn";

import { useEditor } from "./context";

/* Move, copy, hide and delete: the same buttons for sections, cards and list items. */

const PATHS: Record<string, ReactNode> = {
  up: <path d="m6 14 6-6 6 6" />,
  down: <path d="m6 10 6 6 6-6" />,
  copy: (
    <>
      <rect x="8.5" y="8.5" width="11" height="11" rx="2.5" />
      <path d="M15.5 5.5v-.5a1.5 1.5 0 0 0-1.5-1.5H5.5A1.5 1.5 0 0 0 4 5v8.5A1.5 1.5 0 0 0 5.5 15" />
    </>
  ),
  hide: <path d="M4 4l16 16M10 6.3A9 9 0 0 1 21 12a12 12 0 0 1-2 2.8M6.5 7.5A12 12 0 0 0 3 12c1.8 3.6 5 6 9 6 1.5 0 2.8-.3 4-.9" />,
  show: (
    <>
      <path d="M3 12c1.8-3.6 5-6 9-6s7.2 2.4 9 6c-1.8 3.6-5 6-9 6s-7.2-2.4-9-6z" />
      <circle cx="12" cy="12" r="2.5" />
    </>
  ),
  delete: <path d="M5 7h14M10 7V4.5h4V7M7 7l.8 12.5h8.4L17 7M10.5 11v5M13.5 11v5" />,
  add: <path d="M12 5v14M5 12h14" />,
};

export function ActionIcon({ name }: { name: keyof typeof PATHS }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="size-4 shrink-0"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {PATHS[name]}
    </svg>
  );
}

const actionClass =
  "inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-line bg-white px-3 text-sm font-semibold text-navy " +
  "hover:border-navy/40 hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none " +
  "disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:border-line disabled:hover:bg-white";

export function ActionButton({
  id,
  icon,
  label,
  of,
  danger,
  compact,
  disabled,
  onClick,
}: {
  id?: string;
  icon: keyof typeof PATHS;
  label: string;
  /** What it acts on, for screen readers: "Move up Card 2". */
  of?: string;
  danger?: boolean;
  /** Icon only. */
  compact?: boolean;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      id={id}
      type="button"
      title={compact ? label : undefined}
      disabled={disabled}
      onClick={onClick}
      className={cn(actionClass, compact && "w-10 justify-center px-0", danger && "text-red-800 hover:border-red-700 hover:bg-red-50")}
    >
      <ActionIcon name={icon} />
      <span className={cn(compact && "sr-only")}>{label}</span>
      {of && <span className="sr-only"> {of}</span>}
    </button>
  );
}

/** Up and down buttons. The keyboard focus follows the thing that moved. */
export function MoveButtons<T>({
  list,
  index,
  path,
  name,
  compact,
  first = 0,
}: {
  list: T[];
  index: number;
  /** Where the list is stored. */
  path: string;
  name: string;
  compact?: boolean;
  /** The highest place allowed (the page banner stays first). */
  first?: number;
}) {
  const { edit, say } = useEditor();
  const id = useId();
  const move = (to: number) => {
    edit(path, moved(list, index, to));
    say(`“${name}” is now number ${to + 1} of ${list.length}.`);
    window.requestAnimationFrame(() => {
      const [same, other] = to < index ? ["up", "down"] : ["down", "up"];
      const button = document.getElementById(`${id}${same}`) as HTMLButtonElement | null;
      (button?.disabled ? document.getElementById(`${id}${other}`) : button)?.focus();
    });
  };
  const shared = { of: name, compact };
  return (
    <>
      <ActionButton {...shared} id={`${id}up`} icon="up" label="Move up" disabled={index <= first} onClick={() => move(index - 1)} />
      <ActionButton
        {...shared}
        id={`${id}down`}
        icon="down"
        label="Move down"
        disabled={index < first || index === list.length - 1}
        onClick={() => move(index + 1)}
      />
    </>
  );
}

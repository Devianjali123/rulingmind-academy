"use client";

import { createContext, useContext } from "react";

import type { Library, Problems } from "@/lib/admin/editor";
import type { PageRow } from "@/lib/admin/cms";

export type DeleteRequest = { name: string; what: string; detail?: string; run: () => void };

type EditorContextValue = {
  library: Library;
  /** Website pages, for choosing links. */
  pages: Pick<PageRow, "path" | "title">[];
  problems: Problems;
  edit: (path: string, value: unknown) => void;
  /** Tell the person what just happened (also read by screen readers). */
  say: (message: string) => void;
  /** Ask first, then delete. The deletion can be undone until the next change. */
  confirmDelete: (request: DeleteRequest) => void;
};

export const EditorContext = createContext<EditorContextValue | null>(null);

export function useEditor() {
  const value = useContext(EditorContext);
  if (!value) throw new Error("useEditor must be used inside the page editor");
  return value;
}

/** The id of a field's control, so that error messages can move the cursor there. */
export const fieldId = (path: string) => `field-${path.replace(/[^A-Za-z0-9]+/g, "-")}`;

const within = (path: string, parent: string) => path === parent || /^[.[]/.test(path.slice(parent.length));
export const problemsWithin = (problems: Problems, parent: string) =>
  Object.keys(problems).filter((path) => path.startsWith(parent) && within(path, parent));

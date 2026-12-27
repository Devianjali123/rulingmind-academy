"use client";

import { memo, useId, useState, type ReactNode } from "react";

import { Badge } from "@/components/admin/ui";
import {
  copyItem,
  isBlank,
  isEmptyValue,
  itemName,
  newItem,
  problemWith,
  type Block,
  type FieldSpec,
  type Item,
  type NamedField,
  type Values,
} from "@/lib/admin/editor";
import { cn } from "@/lib/cn";
import type { MediaRef } from "@/lib/cms/document";

import { fieldId, problemsWithin, useEditor } from "./context";
import { CheckControl, ChoiceControl, HrefControl, PickerControl, ReferenceControl, TextControl } from "./controls";
import { ActionButton, MoveButtons } from "./EntryActions";
import { ImageControl, UploadControl } from "./ImageControl";
import { RichTextControl } from "./RichTextControl";

function Chevron({ open }: { open: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className={cn("size-4 shrink-0 text-gold-dark transition-transform", open && "rotate-90")}
      fill="none"
      stroke="currentColor"
      strokeWidth={2.2}
    >
      <path d="m9 6 6 6-6 6" />
    </svg>
  );
}

/** A heading that opens and closes its content. Opens by itself when something inside needs attention. */
export function Disclosure({
  title,
  startOpen,
  attention,
  className,
  children,
}: {
  title: ReactNode;
  startOpen: boolean;
  attention: boolean;
  className?: string;
  children: ReactNode;
}) {
  const [chosen, setChosen] = useState(startOpen);
  const open = chosen || attention;
  return (
    <details open={open} className={cn("group rounded-xl border", attention ? "border-red-700/40" : "border-line", className)}>
      <summary
        onClick={(event) => {
          event.preventDefault();
          setChosen(!open);
        }}
        className="flex min-h-12 cursor-pointer list-none items-center gap-3 rounded-xl px-4 py-2.5 text-sm font-semibold text-navy hover:bg-mist focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none [&::-webkit-details-marker]:hidden"
      >
        <Chevron open={open} />
        {title}
      </summary>
      {open && <div className="border-t border-line px-4 py-5">{children}</div>}
    </details>
  );
}

/**
 * The fields of a section or card. Optional fields that are empty when the
 * editor opens are kept together at the end, so that the existing content
 * comes first.
 */
export function FieldList({ fields, values, path }: { fields: NamedField[]; values: Values; path: string }) {
  const { problems } = useEditor();
  const [empty] = useState(
    () =>
      new Set(
        isBlank(fields, values)
          ? [] // Just added: every field is worth seeing.
          : fields
              .filter((field) => !field.required && field.kind !== "items" && isEmptyValue(values[field.name]))
              .map((field) => field.name),
      ),
  );
  const row = (field: NamedField) => (
    <FieldEditor key={field.name} spec={field} value={values[field.name]} path={`${path}.${field.name}`} />
  );
  const optional = fields.filter((field) => empty.has(field.name));
  const attention = optional.some((field) => problemsWithin(problems, `${path}.${field.name}`).length > 0);
  return (
    <div className="flex flex-col gap-5">
      {fields.filter((field) => !empty.has(field.name)).map(row)}
      {optional.length > 0 && (
        <Disclosure
          title={`Optional fields that are empty (${optional.length})`}
          startOpen={false}
          attention={attention}
          className="border-dashed"
        >
          <p className="mb-5 text-xs leading-relaxed text-slate-text">
            These are empty, so nothing is shown for them. Some may not appear in the current design.
          </p>
          <div className="flex flex-col gap-5">{optional.map(row)}</div>
        </Disclosure>
      )}
    </div>
  );
}

function Fixed({ label, value, why }: { label: string; value: string; why: string }) {
  return (
    <div className="text-sm">
      <p className="font-semibold text-navy">{label}</p>
      <p className="mt-1 text-navy">{value || "Not set"}</p>
      <p className="mt-1 text-xs text-slate-text">{why}</p>
    </div>
  );
}

/** Cards, buttons, questions and other lists: add, copy, move, hide and delete. */
function ItemList({ spec, items, path }: { spec: FieldSpec; items: Item[]; path: string }) {
  const { problems, edit, say } = useEditor();
  const label = spec.itemLabel ?? "Item";
  const max = spec.maxItems ?? 24;
  const fields = spec.fields ?? [];
  // The form's own fields and choices exist in code; only their wording is editable.
  const managed = !fields.some((field) => field.fixed);
  const full = items.length >= max;
  const error = problems[path];
  return (
    <fieldset id={fieldId(path)} tabIndex={-1} className="min-w-0 outline-none">
      <legend className="mb-2 text-sm font-semibold text-navy">
        {spec.label} <span className="font-normal text-slate-text">({items.length})</span>
      </legend>
      {items.length > 0 && (
        <ol className="mb-2 flex flex-col gap-2">
          {items.map((item, n) => (
            <ItemRow key={item.id} {...{ item, items, label, fields, path, managed, full }} index={n} />
          ))}
        </ol>
      )}
      {error && <p className="mb-2 text-sm font-medium text-red-800">{error}</p>}
      {managed ? (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <ActionButton
            icon="add"
            label={`Add ${label.toLowerCase()}`}
            disabled={full}
            onClick={() => {
              edit(path, [...items, newItem(spec)]);
              say(`${label} ${items.length + 1} was added. Fill it in, then save the draft.`);
            }}
          />
          <span className="text-xs text-slate-text">
            {full ? `This list is full (${max} at most).` : items.length === 0 && "This list is empty."}
          </span>
        </div>
      ) : (
        <p className="text-xs text-slate-text">This list belongs to the form, so items cannot be added or removed.</p>
      )}
    </fieldset>
  );
}

function ItemRow({
  item,
  items,
  index,
  label,
  fields,
  path,
  managed,
  full,
}: {
  item: Item;
  items: Item[];
  index: number;
  label: string;
  fields: NamedField[];
  path: string;
  managed: boolean;
  full: boolean;
}) {
  const { library, problems, edit, say, confirmDelete } = useEditor();
  const bodyId = useId();
  const at = `${path}[${index}]`;
  const [chosen, setChosen] = useState(() => items.length === 1 || isBlank(fields, item));
  const attention = problemsWithin(problems, at).length > 0;
  const open = chosen || attention;
  const text = itemName(library, item);
  const name = text || `${label} ${index + 1}`;
  return (
    <li className={cn("rounded-xl border", attention ? "border-red-700/40" : "border-line")}>
      <div className="flex items-center gap-1 pr-1.5">
        <button
          type="button"
          onClick={() => setChosen(!open)}
          aria-expanded={open}
          aria-controls={bodyId}
          className="flex min-h-12 min-w-0 flex-1 items-center gap-3 rounded-xl px-4 py-2.5 text-left text-sm font-semibold text-navy hover:bg-mist focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
        >
          <Chevron open={open} />
          <span className={cn("min-w-0 flex-1 truncate", !item.visible && "opacity-60")}>
            <span className="font-normal text-slate-text">
              {label} {index + 1}
            </span>
            {text && <span className="ml-2">{text}</span>}
          </span>
          {!item.visible && <Badge tone="slate">Hidden</Badge>}
        </button>
        {managed && items.length > 1 && <MoveButtons list={items} index={index} path={path} name={name} compact />}
      </div>
      {open && (
        <div id={bodyId} className="border-t border-line px-4 py-4">
          {managed && (
            <div role="group" aria-label={`Actions for ${name}`} className="mb-5 flex flex-wrap gap-2">
              <ActionButton
                icon="copy"
                label="Duplicate"
                of={name}
                disabled={full}
                onClick={() => {
                  edit(path, items.toSpliced(index + 1, 0, copyItem(item)));
                  say(`A copy of “${name}” was added below it.`);
                }}
              />
              <ActionButton
                icon={item.visible ? "hide" : "show"}
                label={item.visible ? "Hide" : "Show"}
                of={name}
                onClick={() => {
                  edit(`${at}.visible`, !item.visible);
                  say(item.visible ? `“${name}” is hidden. Its content is kept.` : `“${name}” is shown again.`);
                }}
              />
              <ActionButton
                icon="delete"
                label="Delete"
                of={name}
                danger
                onClick={() =>
                  confirmDelete({
                    name,
                    what: label.toLowerCase(),
                    run: () => edit(path, items.toSpliced(index, 1)),
                  })
                }
              />
            </div>
          )}
          <FieldList fields={fields} values={item} path={at} />
        </div>
      )}
    </li>
  );
}

/** One field of any kind. Redraws only when its own value or the list of problems changes. */
export const FieldEditor = memo(function FieldEditor({
  spec,
  value,
  path,
}: {
  spec: FieldSpec;
  value: unknown;
  path: string;
}) {
  const { problems, edit } = useEditor();
  const [original] = useState(value);
  const [left, setLeft] = useState(false);
  const id = fieldId(path);

  if (spec.kind === "items") return <ItemList spec={spec} items={value as Item[]} path={path} />;
  if (spec.fields) {
    return (
      <fieldset className="min-w-0 rounded-xl border border-line p-4">
        <legend className="px-1.5 text-sm font-semibold text-navy">{spec.label}</legend>
        {spec.help && <p className="mb-4 text-xs text-slate-text">{spec.help}</p>}
        <div className="flex flex-col gap-5">
          {spec.kind === "image" && <ImageControl spec={spec} value={value as Values} path={path} />}
          {spec.fields.filter((field) => !(field.picker === "illustration" && (value as Values).media)).map((field) => (
            <FieldEditor
              key={field.name}
              // An optional link or image may stay completely empty.
              spec={field.required && !spec.required && isEmptyValue(value) ? { ...field, required: false } : field}
              value={(value as Values)[field.name]}
              path={`${path}.${field.name}`}
            />
          ))}
        </div>
      </fieldset>
    );
  }
  if (spec.fixed) {
    return <Fixed label={spec.label} value={String(value)} why="Used by the website code, so it cannot be changed here." />;
  }
  if (spec.lockedOnceSet && original) {
    return (
      <Fixed
        label={spec.label}
        value={String(value)}
        why="Saved with each submission, so it cannot be changed. Hide the choice instead."
      />
    );
  }

  if (spec.kind === "upload") return <UploadControl spec={spec} value={value as { media?: MediaRef }} path={path} />;

  // Show a problem after the person leaves the field, not while they type.
  const error = problems[path] ?? (left && value !== original ? problemWith(spec, value) : undefined);
  const shared = {
    id,
    spec,
    error,
    onChange: (next: unknown) => edit(path, next),
    onBlur: () => setLeft(true),
  };
  if (spec.kind === "reference") return <ReferenceControl {...shared} value={value as string | number | null} />;
  if (spec.kind === "boolean") return <CheckControl {...shared} value={value as boolean} />;
  if (spec.kind === "richtext") return <RichTextControl {...shared} value={value as Block[]} />;
  if (spec.kind === "href") return <HrefControl {...shared} value={value as string} />;
  if (spec.kind === "choice") {
    return spec.picker ? (
      <PickerControl {...shared} value={value as string} />
    ) : (
      <ChoiceControl {...shared} value={value as string} />
    );
  }
  return <TextControl {...shared} value={value as string} />;
});

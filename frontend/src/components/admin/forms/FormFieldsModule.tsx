"use client";

import Link from "next/link";
import { useEffect, useId, useMemo, useState, type ReactNode } from "react";

import { linkButton, Pending } from "@/components/admin/cms";
import { AdminButton, Alert, Badge, PageTitle, Panel, SelectField, TextField, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { useAdminData } from "@/lib/admin/cms";
import {
  blankExtra,
  extraCount,
  fieldChanges,
  isExtra,
  newId,
  problemsByItem,
  textTotal,
  type CoreInfo,
  type FieldChoice,
  type FieldItem,
  type FieldManager,
  type FieldRules,
} from "@/lib/admin/formFields";
import { cn } from "@/lib/cn";

type Problems = ReturnType<typeof problemsByItem>;
const NO_PROBLEMS: Problems = { byItem: new Map(), general: [] };

/**
 * The field list of one website form (Form Field Manager FM-4). A Super Admin
 * changes the DRAFT only: order, which optional fields are shown, and up to eight
 * additional fields. Publishing stays the normal review by a second person.
 * Everyone else who may view the CMS sees the lists without controls.
 */
export function FormFieldsModule({ form }: { form: string }) {
  const safe = /^[a-z-]{1,40}$/.test(form) ? form : "unknown";
  const { data, error, reload } = useAdminData<FieldManager>(`cms/forms/${safe}/fields`);
  if (!data) return <Pending error={error} label="Loading the form fields…" />;
  if (!data.page || !data.draft || !data.core || !data.parts) {
    return (
      <>
        <PageTitle title={`Fields: ${data.title}`} />
        <div className="mt-4">
          <Alert tone="info">No page has this form yet.</Alert>
        </div>
      </>
    );
  }
  return <Manager key={`${data.page.id}-${data.page.lockVersion}`} data={data} reload={reload} />;
}

function Manager({ data, reload }: { data: FieldManager; reload: () => void }) {
  const toast = useToast();
  const page = data.page!;
  const rules = data.rules;
  const core = useMemo(() => new Map((data.core ?? []).map((info) => [info.field, info])), [data.core]);
  const parts = data.parts ?? [];
  const locked = data.locked ?? {};
  const editable = data.mayEdit && page.inDraft;
  const [items, setItems] = useState<FieldItem[]>(data.draft ?? []);
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<Problems>(NO_PROBLEMS);
  const [failure, setFailure] = useState<{ text: string; conflict: boolean } | null>(null);
  const [addTo, setAddTo] = useState(parts[0]?.group ?? "");

  const saved = JSON.stringify(data.draft ?? []);
  const changed = JSON.stringify(items) !== saved;
  const count = extraCount(items);
  const total = textTotal(items, rules);
  const sincePublished = fieldChanges(data.published, items);

  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  const update = (index: number, next: FieldItem) => setItems((list) => list.map((item, n) => (n === index ? next : item)));

  /** Swap with the previous or next field of the same part. */
  function move(index: number, step: -1 | 1) {
    setItems((list) => {
      const group = partOf(list[index], core);
      let other = index + step;
      while (other >= 0 && other < list.length && partOf(list[other], core) !== group) other += step;
      if (other < 0 || other >= list.length) return list;
      const next = [...list];
      [next[index], next[other]] = [next[other], next[index]];
      return next;
    });
  }

  function add() {
    const ids = new Set(items.map((item) => item.id));
    const keys = new Set(items.map((item) => item.field));
    let n = 1;
    while (keys.has(`x_field_${n}`)) n += 1;
    const item = blankExtra(newId("extra", ids), `x_field_${n}`, addTo);
    setItems((list) => [...list, item]);
    setOpen(item.id);
  }

  async function save() {
    setBusy(true);
    setFailure(null);
    setProblems(NO_PROBLEMS);
    try {
      const result = await adminApi<{ saved: boolean }>(`cms/forms/${data.form}/fields`, {
        method: "PUT",
        body: { lockVersion: page.lockVersion, fields: items },
      });
      toast(result.saved ? "Draft saved. Nothing is published." : "Nothing changed.");
      reload();
    } catch (problem) {
      if (problem instanceof AdminApiError) {
        const found = problemsByItem(problem.errors);
        setProblems(found);
        setFailure({ text: problem.message, conflict: problem.status === 409 });
        const first = [...found.byItem.keys()].sort((a, b) => a - b)[0];
        if (first !== undefined) setOpen(items[first]?.id ?? null);
      } else {
        setFailure({ text: "Something went wrong. Please try again.", conflict: false });
      }
    }
    setBusy(false);
  }

  return (
    <>
      <PageTitle
        title={`Fields: ${data.title}`}
        description="The order of the fields, which optional fields are shown, and additional fields. Changes are saved as a draft and published through the normal review by a second person."
        actions={
          <Link href="/admin/forms" className={linkButton}>
            Back to forms
          </Link>
        }
      />
      <div className="mt-4 flex flex-col gap-4">
        {!data.mayEdit && <Alert tone="info">Only a Super Admin can change form fields. You can see them here.</Alert>}
        {data.mayEdit && !page.inDraft && (
          <Alert tone="error">The draft of this page no longer holds the form. Open the page to check it.</Alert>
        )}
        <Panel title="Rules">
          <ul className="flex list-disc flex-col gap-1.5 pl-5 text-sm text-navy">
            <li>
              Additional fields: <strong>{count}</strong> of {rules.maxExtra}. Switched-off fields count too.
            </li>
            <li>
              Switched-on text fields allow <strong>{total.toLocaleString("en-IN")}</strong> of{" "}
              {rules.textTotal.toLocaleString("en-IN")} characters together.
            </li>
            <li>
              Types: {rules.types.map((type) => type.label).join(", ")}. Short text up to{" "}
              {rules.lengthLimit.text} characters, long text up to {rules.lengthLimit.textarea.toLocaleString("en-IN")},
              numbers from {rules.numberMin} to {rules.numberMax.toLocaleString("en-IN")}, up to {rules.maxChoices}{" "}
              choices.
            </li>
            <li>
              Once published, an additional field keeps its key, type and choice values. It cannot be removed, only
              switched off; a choice can only be hidden.
            </li>
            <li>The fields the form needs stay, and the class and programme are always shown.</li>
            <li>{rules.blockedHelp}</li>
            {rules.studentContactHelp && <li>{rules.studentContactHelp}</li>}
            <li>
              Publishing needs a second person (another Super Admin or a Publisher), who confirms that the privacy
              notice covers any information newly collected or newly required.
            </li>
          </ul>
        </Panel>
        {data.published && (
          <Panel title="Changes since the published version">
            {sincePublished.length ? (
              <ul className="flex list-disc flex-col gap-1 pl-5 text-sm text-navy">
                {sincePublished.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-text">None: the draft field list is the published one.</p>
            )}
          </Panel>
        )}
        {!data.published && (
          <p className="text-sm text-slate-text">
            {data.draftIsDefault
              ? "This form has no field list yet: it is exactly as built in code. The list below starts from that."
              : "No field list is published yet. Until one is, the live form is exactly as built in code."}
          </p>
        )}

        {problems.general.length > 0 && (
          <Alert tone="error" title="Please fix these problems">
            <ul className="list-disc pl-5">
              {problems.general.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </Alert>
        )}

        {parts.map((part) => {
          const inPart = items
            .map((item, index) => ({ item, index }))
            .filter(({ item }) => partOf(item, core) === part.group);
          return (
            <Panel key={part.group} title={part.legend} description={`${inPart.length} fields, in the order shown.`}>
              <ol className="flex flex-col gap-3">
                {inPart.map(({ item, index }, position) => (
                  <FieldCard
                    key={item.id}
                    item={item}
                    info={core.get(item.field)}
                    rules={rules}
                    parts={parts}
                    locked={locked[item.field]}
                    editable={editable}
                    first={position === 0}
                    last={position === inPart.length - 1}
                    open={open === item.id}
                    onOpen={(on) => setOpen(on ? item.id : null)}
                    onChange={(next) => update(index, next)}
                    onMove={(step) => move(index, step)}
                    onRemove={() => setItems((list) => list.filter((_, n) => n !== index))}
                    problems={problems.byItem.get(index) ?? []}
                    takenIds={new Set(items.flatMap((other) => [other.id, ...other.choices.map((c) => c.id)]))}
                  />
                ))}
              </ol>
            </Panel>
          );
        })}

        {editable && (
          <Panel title="Add an additional field">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <SelectField
                label="Form part"
                value={addTo}
                onChange={setAddTo}
                options={parts.map((part) => ({ value: part.group, label: part.legend }))}
                className="sm:max-w-xs sm:flex-1"
              />
              <AdminButton tone="outline" onClick={add} disabled={count >= rules.maxExtra}>
                Add a field
              </AdminButton>
            </div>
            {count >= rules.maxExtra && (
              <p className="mt-2 text-sm text-slate-text">
                This form has {rules.maxExtra} additional fields, the most allowed.
              </p>
            )}
          </Panel>
        )}

        {failure && (
          <Alert tone="error" title={failure.text}>
            {failure.conflict && (
              <div className="mt-2">
                <AdminButton tone="outline" onClick={reload}>
                  Load the latest version
                </AdminButton>
              </div>
            )}
          </Alert>
        )}

        {editable && (
          <div className="sticky bottom-0 z-10 -mx-1 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-white/95 p-3 shadow-soft backdrop-blur">
            <AdminButton tone="primary" onClick={() => void save()} busy={busy} disabled={!changed}>
              Save draft
            </AdminButton>
            <AdminButton
              tone="outline"
              disabled={!changed || busy}
              onClick={() => {
                setItems(data.draft ?? []);
                setProblems(NO_PROBLEMS);
                setFailure(null);
              }}
            >
              Undo changes
            </AdminButton>
            <p className="text-sm text-slate-text" role="status">
              {changed ? "Unsaved changes." : "No unsaved changes."} Saving never publishes.
            </p>
          </div>
        )}
      </div>
    </>
  );
}

const partOf = (item: FieldItem, core: Map<string, CoreInfo>) =>
  isExtra(item) ? item.group : (core.get(item.field)?.part ?? item.group);

function nameOf(item: FieldItem, info?: CoreInfo) {
  return isExtra(item) ? item.label || item.field : (info?.label ?? item.field);
}

function FieldCard({
  item,
  info,
  rules,
  parts,
  locked,
  editable,
  first,
  last,
  open,
  onOpen,
  onChange,
  onMove,
  onRemove,
  problems,
  takenIds,
}: {
  item: FieldItem;
  info?: CoreInfo;
  rules: FieldRules;
  parts: { group: string; legend: string }[];
  locked?: { type: string; choices: string[] };
  editable: boolean;
  first: boolean;
  last: boolean;
  open: boolean;
  onOpen: (on: boolean) => void;
  onChange: (next: FieldItem) => void;
  onMove: (step: -1 | 1) => void;
  onRemove: () => void;
  problems: { key: string; message: string }[];
  takenIds: Set<string>;
}) {
  const uid = useId();
  const extra = isExtra(item);
  const name = nameOf(item, info);
  const typeLabel = rules.types.find((type) => type.value === item.type)?.label ?? item.type;
  const set = <K extends keyof FieldItem>(key: K, value: FieldItem[K]) => onChange({ ...item, [key]: value });
  const problem = (key: string) => problems.find((p) => p.key === key)?.message;
  const other = problems.filter((p) => !EDITOR_KEYS.has(p.key.split(".")[0] ?? "")).map((p) => p.message);

  return (
    <li
      className={cn(
        "rounded-xl border bg-white p-3.5 sm:p-4",
        problems.length ? "border-red-700/40" : "border-line",
        !item.visible && "bg-mist/50",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-semibold break-words text-navy">{name}</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {extra ? <Badge tone="gold">Additional: {typeLabel}</Badge> : <Badge>Built in</Badge>}
            {!extra && info?.alwaysShown && <Badge tone="slate">Always shown</Badge>}
            {!extra && !info?.optional && !info?.alwaysShown && <Badge tone="slate">Needed by the form</Badge>}
            {(extra ? item.required : !info?.optional && !info?.alwaysShown) && <Badge tone="navy">Required</Badge>}
            {(extra ? !item.required : info?.optional) && <Badge tone="slate">Optional</Badge>}
            {!item.visible && <Badge tone="red">Switched off</Badge>}
            {locked && <Badge tone="green">Published</Badge>}
          </div>
          {!extra && item.field === "programme" && (
            <p className="mt-1.5 text-sm text-slate-text">Display only: worked out from the class and never sent.</p>
          )}
          {extra && <p className="mt-1 text-xs break-all text-slate-text">Key: {item.field}</p>}
        </div>
        {editable && (
          <div className="flex flex-wrap gap-2">
            <AdminButton tone="outline" className="min-h-10 px-3" disabled={first} onClick={() => onMove(-1)} aria-label={`Move ${name} up`}>
              Up
            </AdminButton>
            <AdminButton tone="outline" className="min-h-10 px-3" disabled={last} onClick={() => onMove(1)} aria-label={`Move ${name} down`}>
              Down
            </AdminButton>
            {extra && (
              <AdminButton
                tone="ghost"
                className="min-h-10 px-3"
                aria-expanded={open}
                aria-controls={`${uid}-editor`}
                onClick={() => onOpen(!open)}
              >
                {open ? "Close" : "Edit"}
                <span className="sr-only"> {name}</span>
              </AdminButton>
            )}
          </div>
        )}
      </div>

      {other.length > 0 && (
        <div className="mt-3">
          <Alert tone="error">
            <ul className="list-disc pl-5">
              {other.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </Alert>
        </div>
      )}

      {!extra && editable && info?.optional && (
        <div className="mt-3">
          <Tick checked={item.visible} onChange={(on) => set("visible", on)}>
            Show this field on the form
          </Tick>
          {problem("visible") && <p className="mt-1 text-sm text-red-800">{problem("visible")}</p>}
        </div>
      )}

      {extra && editable && open && (
        <div id={`${uid}-editor`} className="mt-4 grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
          <TextField
            label="Key"
            value={item.field}
            onChange={(value) => set("field", value.toLowerCase())}
            help={locked ? "Published: the key cannot change." : rules.keyHelp}
            error={problem("field")}
            disabled={Boolean(locked)}
            maxLength={32}
            spellCheck={false}
            autoCapitalize="off"
          />
          {locked ? (
            <ReadOnly label="Type" value={`${typeLabel} (published: cannot change)`} />
          ) : (
            <SelectField
              label="Type"
              value={item.type}
              onChange={(value) => onChange(retype(item, value as FieldItem["type"], rules))}
              options={rules.types}
              error={problem("type")}
            />
          )}
          <SelectField
            label="Form part"
            value={item.group}
            onChange={(value) => set("group", value)}
            options={parts.map((part) => ({ value: part.group, label: part.legend }))}
            error={problem("group")}
          />
          <TextField label="Label" value={item.label} onChange={(v) => set("label", v)} error={problem("label")} maxLength={120} required />
          <TextField label="Help text (optional)" value={item.help} onChange={(v) => set("help", v)} error={problem("help")} maxLength={300} />
          <TextField
            label="Example or prompt (optional)"
            value={item.placeholder}
            onChange={(v) => set("placeholder", v)}
            error={problem("placeholder")}
            maxLength={120}
          />
          {(item.type === "text" || item.type === "textarea") && (
            <>
              <NumberField label="Shortest answer (optional)" value={item.minLength} onChange={(v) => set("minLength", v)} error={problem("minLength")} />
              <NumberField
                label="Longest answer"
                value={item.maxLength}
                onChange={(v) => set("maxLength", v)}
                error={problem("maxLength")}
                help={`Up to ${rules.lengthLimit[item.type].toLocaleString("en-IN")} characters.`}
              />
            </>
          )}
          {item.type === "number" && (
            <>
              <NumberField label="Smallest number (optional)" value={item.min} onChange={(v) => set("min", v)} error={problem("min")} />
              <NumberField label="Largest number (optional)" value={item.max} onChange={(v) => set("max", v)} error={problem("max")} />
            </>
          )}
          <div className="flex flex-col gap-2 sm:col-span-2">
            <Tick checked={item.required} onChange={(on) => set("required", on)}>
              Required: people must answer it
            </Tick>
            <Tick checked={item.visible} onChange={(on) => set("visible", on)}>
              Switched on: shown on the form
            </Tick>
          </div>
          {item.type === "select" && (
            <Choices
              item={item}
              rules={rules}
              locked={locked?.choices ?? []}
              takenIds={takenIds}
              onChange={(choices) => set("choices", choices)}
              problems={problems}
            />
          )}
          {!locked && (
            <div className="sm:col-span-2">
              <AdminButton tone="danger" onClick={onRemove}>
                Remove this field<span className="sr-only">: {name}</span>
              </AdminButton>
            </div>
          )}
        </div>
      )}
    </li>
  );
}

const EDITOR_KEYS = new Set([
  "field",
  "type",
  "group",
  "label",
  "help",
  "placeholder",
  "minLength",
  "maxLength",
  "min",
  "max",
  "choices",
  "visible",
]);

/** Settings that do not belong to the new type are cleared, as the server requires. */
function retype(item: FieldItem, type: FieldItem["type"], rules: FieldRules): FieldItem {
  const text = type === "text" || type === "textarea";
  return {
    ...item,
    type,
    minLength: text ? item.minLength : null,
    maxLength: text ? Math.min(item.maxLength ?? 100, rules.lengthLimit[type]) : null,
    min: type === "number" ? item.min : null,
    max: type === "number" ? item.max : null,
    choices: type === "select" ? item.choices : [],
  };
}

function Choices({
  item,
  rules,
  locked,
  takenIds,
  onChange,
  problems,
}: {
  item: FieldItem;
  rules: FieldRules;
  locked: string[];
  takenIds: Set<string>;
  onChange: (choices: FieldChoice[]) => void;
  problems: { key: string; message: string }[];
}) {
  const list = item.choices;
  const set = (index: number, next: FieldChoice) => onChange(list.map((c, n) => (n === index ? next : c)));
  const swap = (a: number, b: number) => {
    const next = [...list];
    [next[a], next[b]] = [next[b], next[a]];
    onChange(next);
  };
  const general = problems.filter((p) => p.key === "choices").map((p) => p.message);
  return (
    <fieldset className="flex flex-col gap-3 sm:col-span-2">
      <legend className="text-sm font-semibold text-navy">Choices</legend>
      <p className="text-xs text-slate-text">{rules.choiceHelp}</p>
      {general.map((message) => (
        <p key={message} className="text-sm text-red-800">
          {message}
        </p>
      ))}
      <ol className="flex flex-col gap-3">
        {list.map((choice, index) => {
          const fixed = locked.includes(choice.value);
          const at = (key: string) => problems.find((p) => p.key === `choices[${index}].${key}`)?.message;
          const name = choice.label || choice.value || `Choice ${index + 1}`;
          return (
            <li key={choice.id} className="grid gap-3 rounded-xl border border-line p-3 sm:grid-cols-2">
              <TextField
                label={`Saved value of choice ${index + 1}`}
                value={choice.value}
                onChange={(value) => set(index, { ...choice, value: value.toLowerCase() })}
                disabled={fixed}
                help={fixed ? "Published: the value cannot change." : undefined}
                error={at("value")}
                maxLength={40}
                spellCheck={false}
                autoCapitalize="off"
              />
              <TextField
                label={`Text shown for choice ${index + 1}`}
                value={choice.label}
                onChange={(label) => set(index, { ...choice, label })}
                error={at("label")}
                maxLength={120}
              />
              <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
                <Tick checked={choice.visible} onChange={(on) => set(index, { ...choice, visible: on })}>
                  Shown
                </Tick>
                <AdminButton tone="outline" className="min-h-10 px-3" disabled={index === 0} onClick={() => swap(index, index - 1)} aria-label={`Move ${name} up`}>
                  Up
                </AdminButton>
                <AdminButton
                  tone="outline"
                  className="min-h-10 px-3"
                  disabled={index === list.length - 1}
                  onClick={() => swap(index, index + 1)}
                  aria-label={`Move ${name} down`}
                >
                  Down
                </AdminButton>
                {!fixed && (
                  <AdminButton tone="danger" className="min-h-10 px-3" onClick={() => onChange(list.filter((_, n) => n !== index))}>
                    Remove<span className="sr-only"> {name}</span>
                  </AdminButton>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      <div>
        <AdminButton
          tone="outline"
          disabled={list.length >= rules.maxChoices}
          onClick={() => onChange([...list, { id: newId("choice", takenIds), value: "", label: "", visible: true }])}
        >
          Add a choice
        </AdminButton>
      </div>
    </fieldset>
  );
}

function Tick({ checked, onChange, children }: { checked: boolean; onChange: (on: boolean) => void; children: ReactNode }) {
  return (
    <label className="inline-flex min-h-10 cursor-pointer items-center gap-2.5 text-sm text-navy">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} className="size-5 shrink-0 accent-navy" />
      <span>{children}</span>
    </label>
  );
}

function ReadOnly({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <p className="text-sm font-semibold text-navy">{label}</p>
      <p className="rounded-xl border border-dashed border-line bg-mist/60 px-4 py-3 text-base text-navy">{value}</p>
    </div>
  );
}

function NumberField({
  label,
  value,
  onChange,
  error,
  help,
}: {
  label: string;
  value: number | null;
  onChange: (value: number | null) => void;
  error?: string;
  help?: string;
}) {
  return (
    <TextField
      label={label}
      value={value === null ? "" : String(value)}
      onChange={(text) => {
        const digits = text.replace(/\D/g, "").slice(0, 6);
        onChange(digits === "" ? null : Number(digits));
      }}
      inputMode="numeric"
      maxLength={6}
      error={error}
      help={help}
    />
  );
}

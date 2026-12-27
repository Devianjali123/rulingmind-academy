"use client";

import { useState } from "react";

import { AdminButton, Alert, Badge, Panel, SelectField } from "@/components/admin/ui";
import {
  addableTypes,
  copySection,
  layoutsFor,
  linksTo,
  newSection,
  same,
  sectionName,
  choiceLabel,
  SETTING_LABEL,
  toneLabel,
  type FieldSpec,
  type Library,
  type PageDocument,
  type Section,
  type SectionTypeSpec,
} from "@/lib/admin/editor";
import type { PageKind } from "@/lib/admin/cms";
import { cn } from "@/lib/cn";
import { hidesImage, isAlwaysNavy } from "@/lib/cms/document";

import { fieldId, useEditor } from "./context";
import { CheckControl, controlClass, FieldShell, TextControl } from "./controls";
import { ActionButton, ActionIcon, MoveButtons } from "./EntryActions";
import { Disclosure, FieldEditor, FieldList } from "./FieldEditor";

/* --- the list of parts --- */

export type Part = { key: string; title: string; label: string; changed: boolean; problems: number; hidden?: boolean };

/** A list beside the fields on wide screens, a drop-down on phones. */
export function PartMenu({
  parts,
  noun,
  current,
  adding,
  onChoose,
  onAdd,
}: {
  parts: Part[];
  noun: string;
  current: string;
  adding: boolean;
  onChoose: (key: string) => void;
  /** Missing where the parts are fixed. */
  onAdd?: () => void;
}) {
  const note = (item: Part) => (item.problems ? " (needs correcting)" : item.changed ? " (changed)" : "");
  const add = onAdd && (
    <button
      type="button"
      onClick={onAdd}
      aria-pressed={adding}
      className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-dashed border-gold bg-gold/[0.07] px-3 text-sm font-semibold text-navy hover:bg-gold/20 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
    >
      <ActionIcon name="add" /> Add a section
    </button>
  );
  return (
    <>
      <div className="flex flex-col gap-3 lg:hidden">
        <SelectField
          label={`Part of the ${noun}`}
          value={current}
          onChange={onChoose}
          options={parts.map((item) => ({
            value: item.key,
            label: `${item.title}${item.hidden ? " (hidden)" : ""}${note(item)}`,
          }))}
        />
        {add}
      </div>
      <nav
        aria-label={`Parts of this ${noun}`}
        className="sticky top-24 hidden max-h-[calc(100dvh-12rem)] overflow-y-auto rounded-[var(--radius-card)] border border-line bg-white p-2 shadow-soft lg:block"
      >
        <ol>
          {parts.map((item) => {
            const active = item.key === current && !adding;
            return (
              <li key={item.key} className={cn(item.key === "breadcrumbs" && "mt-2 border-t border-line pt-2")}>
                <button
                  type="button"
                  onClick={() => onChoose(item.key)}
                  aria-current={active ? "true" : undefined}
                  className={cn(
                    "flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left",
                    "focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none",
                    active ? "bg-navy text-white" : "text-navy hover:bg-mist",
                  )}
                >
                  <span className={cn("min-w-0 flex-1", item.hidden && "opacity-60")}>
                    <span className="block truncate text-sm font-semibold">{item.title}</span>
                    <span className={cn("block truncate text-xs", active ? "text-white/70" : "text-slate-text")}>
                      {item.hidden && "Hidden, "}
                      {item.label}
                    </span>
                  </span>
                  {(item.problems > 0 || item.changed) && (
                    <span className={cn("size-2.5 shrink-0 rounded-full", item.problems ? "bg-red-600" : "bg-gold")}>
                      <span className="sr-only">{item.problems ? "Needs correcting" : "Changed"}</span>
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ol>
        {add && <div className="mt-2 border-t border-line pt-2">{add}</div>}
      </nav>
    </>
  );
}

/* --- adding a section --- */

export function AddSection({
  document,
  library,
  kind,
  after,
  onAdded,
  onClose,
}: {
  document: PageDocument;
  library: Library;
  kind: PageKind;
  /** Suggested place: below the section that was open. */
  after: number;
  onAdded: (section: Section) => void;
  onClose: () => void;
}) {
  const { edit, say } = useEditor();
  const { sections } = document;
  const banner = sections[0]?.type === "hero";
  const [place, setPlace] = useState(String(after < 0 ? sections.length : after + 1));
  const full = sections.length >= library.limits.sections;
  const add = (type: SectionTypeSpec) => {
    const section = newSection(type, kind);
    edit("sections", sections.toSpliced(type.key === "hero" ? 0 : Number(place), 0, section));
    say(`“${type.label}” was added. Fill it in, then save the draft.`);
    onAdded(section);
  };
  return (
    <Panel
      title="Add a section"
      description="Choose where it goes, then the kind of section. It starts empty."
      actions={
        <AdminButton tone="ghost" onClick={onClose}>
          Close
        </AdminButton>
      }
    >
      {full ? (
        <Alert tone="info">
          This page already has {sections.length} sections, the most a page can have. Delete one before you add another.
        </Alert>
      ) : (
        <div className="flex flex-col gap-5">
          <SelectField
            label="Position"
            value={place}
            onChange={setPlace}
            options={[
              ...(banner ? [] : [{ value: "0", label: "At the top of the page" }]),
              ...sections.map((section, n) => ({
                value: String(n + 1),
                label: `${n === sections.length - 1 ? "At the end, below" : "Below"} “${sectionName(library, section).title}”`,
              })),
            ]}
          />
          <ul className="grid gap-2 sm:grid-cols-2">
            {addableTypes(library, document, kind).map((type) => (
              <li key={type.key}>
                <button
                  type="button"
                  onClick={() => add(type)}
                  className="flex h-full w-full flex-col gap-1 rounded-xl border border-line bg-white p-4 text-left hover:border-gold hover:bg-gold/[0.06] focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
                >
                  <span className="text-sm font-semibold text-navy">{type.label}</span>
                  <span className="text-xs leading-relaxed text-slate-text">
                    {type.description}
                    {type.key === "hero" && " It is always placed first."}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}

/* --- one section --- */

const spec = (kind: FieldSpec["kind"], name: string, help: string, maxLength?: number): FieldSpec => ({
  kind,
  label: SETTING_LABEL[name],
  required: false,
  help,
  maxLength,
});
const JOINED = spec("boolean", "joined", "Shows both sections in one band, without a gap between them.");
const ANCHOR = spec(
  "text",
  "anchor",
  "Lets a link go straight to this section, for example boards for #boards. If you change it, existing links to it stop working.",
  40,
);

/** Layout, background and spacing. The design itself is website code; the choice is data. */
function Design({ section, path, type, kind }: { section: Section; path: string; type: SectionTypeSpec; kind: PageKind }) {
  const { library, problems, edit } = useEditor();
  const at = `${path}.settings`;
  const { settings } = section;
  const anchorError = problems[`${at}.anchor`];
  const choice = (name: string, help: string, options: { value: string; label: string }[]) => {
    const id = fieldId(`${at}.${name}`);
    return (
      <FieldShell id={id} label={SETTING_LABEL[name]} help={help}>
        <select
          id={id}
          value={String(settings[name])}
          onChange={(event) => edit(`${at}.${name}`, event.target.value)}
          aria-describedby={`${id}-help`}
          className={cn(controlClass, "border-line hover:border-navy/30")}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </FieldShell>
    );
  };
  const layout = String(settings.layout);
  const navy = isAlwaysNavy(section.type, layout);
  const ownSpacing = section.type === "hero" || (section.type === "cta_band" && layout === "band");
  const layouts = layoutsFor(type, kind).map((layout) => ({ value: layout.key, label: layout.label }));
  return (
    <Disclosure title="Design: layout, background and spacing" startOpen={false} attention={Boolean(anchorError)} className="mb-6">
      <div className="grid gap-5 sm:grid-cols-2">
        {choice(
          "layout",
          layouts.length > 1 ? "How the content is arranged. The content itself stays." : "This kind of section has one layout here.",
          layouts,
        )}
        {choice("tone", navy ? "This design is always navy, so the background choice has no effect." : "Automatic uses the background chosen by the website design.", library.tones.map((value) => ({ value, label: toneLabel(value) })))}
        {choice("spacing", ownSpacing ? "This design has its own spacing, so this choice has no effect." : "Automatic suits most sections.", library.spacing.map((value) => ({ value, label: choiceLabel(value) })))}
        <TextControl
          id={fieldId(`${at}.anchor`)}
          spec={ANCHOR}
          value={String(settings.anchor ?? "")}
          error={anchorError}
          onChange={(value) => edit(`${at}.anchor`, value.trim().replace(/^#/, ""))}
        />
        {path !== "sections[0]" && (
          <CheckControl
            id={fieldId(`${at}.joined`)}
            spec={JOINED}
            value={Boolean(settings.joined)}
            onChange={(value) => edit(`${at}.joined`, value)}
          />
        )}
      </div>
    </Disclosure>
  );
}

/** The fields and controls of one section. Only this section is on screen. */
export function SectionEditor({
  section,
  before,
  document,
  kind,
  mayApprove,
  changed,
  onUndo,
  onOpen,
}: {
  section: Section;
  /** The same section in the saved draft; missing for a section that was just added. */
  before: Section | undefined;
  document: PageDocument;
  kind: PageKind;
  mayApprove: boolean;
  changed: boolean;
  onUndo: () => void;
  onOpen: (section: Section) => void;
}) {
  const { library, edit, say, confirmDelete } = useEditor();
  const { sections } = document;
  const index = sections.indexOf(section);
  const path = `sections[${index}]`;
  const type = library.sectionTypes.find((item) => item.key === section.type);
  if (!type) return <Alert tone="error">This kind of section is not known to the editor.</Alert>;

  const { title } = sectionName(library, section);
  const isBanner = section.type === "hero";
  const first = sections[0]?.type === "hero" ? 1 : 0;
  const approved = section.wording === "approved";
  const lostApproval = before?.wording === "approved" && !approved && !same(before.content, section.content);
  const links = linksTo(document, section);
  const duplicate = () => {
    const copy = copySection(section);
    edit("sections", sections.toSpliced(index + 1, 0, copy));
    say(`A copy of “${title}” was added below it. You are now editing the copy.`);
    onOpen(copy);
  };
  const remove = () =>
    confirmDelete({
      name: title,
      what: "section",
      detail: [
        isBanner && "This is the page banner with the main title. A page without it has no main title.",
        links > 0 && `${links === 1 ? "A link" : `${links} links`} on this page leads to this section and would stop working.`,
      ]
        .filter(Boolean)
        .join(" "),
      run: () => {
        edit("sections", sections.toSpliced(index, 1));
        const neighbour = sections[index + 1] ?? sections[index - 1];
        if (neighbour) onOpen(neighbour);
      },
    });

  return (
    <Panel
      title={title}
      description={type.description}
      actions={
        changed &&
        before && (
          <AdminButton tone="ghost" onClick={onUndo}>
            Undo changes here
          </AdminButton>
        )
      }
    >
      <div role="group" aria-label={`Actions for the section ${title}`} className="mb-4 flex flex-wrap gap-2">
        {!isBanner && <MoveButtons list={sections} index={index} path="sections" name={title} first={first} />}
        {!type.unique && !type.locked && (
          <ActionButton icon="copy" label="Duplicate" disabled={sections.length >= library.limits.sections} onClick={duplicate} />
        )}
        <ActionButton
          icon={section.visible ? "hide" : "show"}
          label={section.visible ? "Hide" : "Show"}
          onClick={() => {
            edit(`${path}.visible`, !section.visible);
            say(section.visible ? `“${title}” is hidden. Its content is kept.` : `“${title}” is shown again.`);
          }}
        />
        {!type.locked && <ActionButton icon="delete" label="Delete" danger onClick={remove} />}
      </div>
      {type.locked && (
        <p className="mb-4 text-xs text-slate-text">
          The form belongs to the website code, so this section can be hidden but not copied or deleted.
        </p>
      )}
      <div className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl bg-mist/70 px-4 py-3 text-sm text-slate-text">
        {!before && <Badge tone="navy">New, not saved yet</Badge>}
        <Badge tone={approved ? "green" : "gold"}>{approved ? "Wording approved" : "Draft wording"}</Badge>
        {!section.visible && <Badge tone="slate">Hidden</Badge>}
        {mayApprove ? (
          <label className="flex min-h-9 cursor-pointer items-center gap-2 font-semibold text-navy">
            <input
              type="checkbox"
              checked={approved}
              onChange={(event) => edit(`${path}.wording`, event.target.checked ? "approved" : "draft")}
              className="size-5 accent-navy"
            />
            I approve the wording of this section
          </label>
        ) : (
          <span>Only a Publisher or Super Admin can approve wording.</span>
        )}
        {lostApproval && <span>The content changed, so this section needs approval again.</span>}
      </div>
      <Design section={section} path={path} type={type} kind={kind} />
      {hidesImage(section.type, String(section.settings.layout), section.content) && (
        <div className="mb-6">
          <Alert tone="info">
            This design does not show the uploaded image
            {["programme_overview", "class_overview"].includes(section.type) ? " of a class number" : " of this section"}. Remove the image, or
            choose another layout under Design if there is one.
          </Alert>
        </div>
      )}
      <FieldList fields={type.fields} values={section.content} path={`${path}.content`} />
    </Panel>
  );
}

/** One part of a site-wide area: only its fields. */
export function AreaPartEditor({ section, path, changed, onUndo }: { section: Section; path: string; changed: boolean; onUndo: () => void }) {
  const type = useEditor().library.sectionTypes.find((item) => item.key === section.type);
  if (!type) return null;
  return (
    <Panel
      title={type.label}
      description={type.description}
      actions={
        changed && (
          <AdminButton tone="ghost" onClick={onUndo}>
            Undo changes here
          </AdminButton>
        )
      }
    >
      <FieldList fields={type.fields} values={section.content} path={`${path}.content`} />
    </Panel>
  );
}

/** The search text or the breadcrumbs. */
export function PageTextEditor({
  part,
  document,
  changed,
  onUndo,
}: {
  part: "seo" | "breadcrumbs";
  document: PageDocument;
  changed: boolean;
  onUndo: () => void;
}) {
  const { library } = useEditor();
  const undo = changed && (
    <AdminButton tone="ghost" onClick={onUndo}>
      Undo changes here
    </AdminButton>
  );
  return part === "seo" ? (
    <Panel
      title={library.seo.label}
      description="Used by search engines and when the page is shared. Not visible on the page itself."
      actions={undo}
    >
      <FieldList fields={library.seo.fields ?? []} values={document.seo} path="seo" />
    </Panel>
  ) : (
    <Panel title={library.breadcrumbs.label} description="The path of links shown above the page title." actions={undo}>
      <FieldEditor spec={library.breadcrumbs} value={document.breadcrumbs} path="breadcrumbs" />
    </Panel>
  );
}

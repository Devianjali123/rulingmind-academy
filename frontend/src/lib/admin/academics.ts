"use client";

import { useCallback, useEffect, useState } from "react";

import { adminApi, AdminApiError } from "./api";

/** Academic records: what each kind of record is made of, and how it is loaded. */

export type ResourceKey =
  | "programmes"
  | "class-levels"
  | "boards"
  | "subjects"
  | "offerings"
  | "courses"
  | "academic-years"
  | "delivery-modes"
  | "batches"
  | "fees";

export type AcademicRow = {
  id: number;
  label: string;
  updatedAt: string;
  isActive: boolean;
  sortOrder: number;
  [field: string]: string | number | boolean | null | number[] | ClassTime[];
};

/** One day of a batch. The times may be left open. */
export type ClassTime = { day: string; startsAt: string | null; endsAt: string | null };
export const DAYS = [
  { value: "mon", label: "Monday" },
  { value: "tue", label: "Tuesday" },
  { value: "wed", label: "Wednesday" },
  { value: "thu", label: "Thursday" },
  { value: "fri", label: "Friday" },
  { value: "sat", label: "Saturday" },
  { value: "sun", label: "Sunday" },
];

export type Use = { kind: string; label: string; pageId: number | null };

export type FieldSpec = {
  key: string;
  label: string;
  /** "code" is fixed once the record exists; "record" points to another kind of record, "subjects" to several offers of one class. */
  kind: "text" | "code" | "number" | "date" | "amount" | "yesno" | "choice" | "record" | "subjects" | "timetable";
  required?: boolean;
  help?: string;
  max?: number;
  options?: { value: string; label: string }[];
  source?: ResourceKey;
};

export type RecordSpec = {
  key: ResourceKey;
  title: string;
  one: string;
  description: string;
  fields: FieldSpec[];
  /** Records people put in their own order. */
  ordered: boolean;
  /** Private until approved, in a step of its own. */
  gate?: { key: "isApproved" | "isPublished"; on: string; off: string; action: string };
};

const name = (max: number, label = "Name"): FieldSpec => ({ key: "name", label, kind: "text", required: true, max });
const code: FieldSpec = {
  key: "key",
  label: "Short code",
  kind: "code",
  required: true,
  max: 40,
  help: "Small letters, numbers and hyphens. It cannot be changed later, because pages use it.",
};
const description = (max: number): FieldSpec => ({ key: "description", label: "Description", kind: "text", max });

export const OFFER_STATUS = [
  { value: "available", label: "Available" },
  { value: "planned", label: "Planned" },
  { value: "paused", label: "Paused" },
  { value: "not_offered", label: "Not offered" },
];
export const statusLabel = (value: string) => OFFER_STATUS.find((option) => option.value === value)?.label ?? "Not entered yet";

/** A combination is never more available than its board and its subject in the class. */
export function countsAs(status: string, board = "", subject = "") {
  if (!status) return "";
  const rank = (value: string) => OFFER_STATUS.findIndex((option) => option.value === value);
  return [status, board, subject].reduce((most, value) => (rank(value) > rank(most) ? value : most));
}

/** In the order in which they are usually entered. */
export const RECORDS: RecordSpec[] = [
  {
    key: "programmes",
    title: "Programmes",
    one: "programme",
    description: "The programme names that classes belong to.",
    ordered: true,
    fields: [name(80), code, description(500)],
  },
  {
    key: "subjects",
    title: "Subjects",
    one: "subject",
    description: "The subjects you teach. Which class offers them is entered for each class.",
    ordered: true,
    fields: [name(80), code, description(500)],
  },
  {
    key: "boards",
    title: "Boards",
    one: "board",
    description: "The boards whose students you support. A board is only named; it does not mean an affiliation.",
    ordered: true,
    fields: [name(120, "Full name"), { key: "shortName", label: "Short name", kind: "text", max: 40 }, code, description(500)],
  },
  {
    key: "courses",
    title: "Courses",
    one: "course",
    description: "Courses you offer. A course covers one or more subjects of one class.",
    ordered: true,
    fields: [
      name(120),
      { ...code, max: 60 },
      {
        key: "offeringIds",
        label: "Subjects",
        kind: "subjects",
        source: "offerings",
        help: "Choose the class, then one or more of its subjects.",
      },
      description(1000),
    ],
  },
  {
    key: "academic-years",
    title: "Academic years",
    one: "academic year",
    description: "The years that batches belong to. Only one can be the current year.",
    ordered: false,
    fields: [
      { ...name(20), help: "For example the two years it covers." },
      { key: "startsOn", label: "First day", kind: "date", required: true },
      { key: "endsOn", label: "Last day", kind: "date", required: true },
      { key: "isCurrent", label: "This is the current academic year", kind: "yesno" },
    ],
  },
  {
    key: "delivery-modes",
    title: "Delivery modes",
    one: "delivery mode",
    description: "How a batch is taught.",
    ordered: true,
    fields: [name(80), code, description(500)],
  },
  {
    key: "batches",
    title: "Batches",
    one: "batch",
    description: "Groups of students in one course and year. A batch is private until you approve it.",
    ordered: true,
    gate: { key: "isPublished", on: "Approved to show", off: "Private", action: "Approve to show" },
    fields: [
      name(120),
      { key: "courseId", label: "Course", kind: "record", source: "courses", required: true },
      { key: "academicYearId", label: "Academic year", kind: "record", source: "academic-years", required: true },
      { key: "deliveryModeId", label: "Delivery mode", kind: "record", source: "delivery-modes" },
      { key: "startsOn", label: "First day", kind: "date" },
      { key: "endsOn", label: "Last day", kind: "date" },
      { key: "capacity", label: "Number of places", kind: "number" },
      { key: "timetable", label: "Days and times", kind: "timetable", help: "Leave this empty until the days are confirmed." },
      {
        key: "status",
        label: "Status",
        kind: "choice",
        required: true,
        options: [
          { value: "planned", label: "Planned" },
          { value: "open", label: "Open for enquiries" },
          { value: "full", label: "Full" },
          { value: "closed", label: "Closed" },
        ],
      },
    ],
  },
  {
    key: "fees",
    title: "Fees",
    one: "fee",
    description: "Fees for a course or a batch. A fee is private until you approve it.",
    ordered: true,
    gate: { key: "isApproved", on: "Approved to show", off: "Private", action: "Approve to show" },
    fields: [
      { key: "label", label: "Name", kind: "text", required: true, max: 120 },
      { key: "courseId", label: "Course", kind: "record", source: "courses", help: "Choose either a course or a batch." },
      { key: "batchId", label: "Batch", kind: "record", source: "batches" },
      { key: "amount", label: "Amount in rupees", kind: "amount", required: true, help: "For example 1500 or 1500.50." },
      {
        key: "period",
        label: "Paid",
        kind: "choice",
        required: true,
        options: [
          { value: "one_time", label: "One time" },
          { value: "monthly", label: "Per month" },
          { value: "quarterly", label: "Per quarter" },
          { value: "term", label: "Per term" },
          { value: "annual", label: "Per year" },
        ],
      },
      { key: "notes", label: "Notes", kind: "text", max: 500 },
    ],
  },
];

/** A class is changed on its own screen. It can never be added, hidden or deleted. */
export const CLASS_FIELDS: FieldSpec[] = [
  name(40),
  { key: "programmeId", label: "Programme", kind: "record", source: "programmes" },
];

export const recordSpec = (key: string) => RECORDS.find((spec) => spec.key === key);

export type AcademicData = Partial<Record<ResourceKey, AcademicRow[]>>;

/** Loads several kinds of records one after another (kind to a small computer). */
export function useAcademics(keys: readonly ResourceKey[]) {
  const wanted = keys.join(",");
  const [round, setRound] = useState(0);
  const [state, setState] = useState<{ wanted: string; data: AcademicData | null; error: string | null; historyReady: boolean }>({
    wanted,
    data: null,
    error: null,
    historyReady: true,
  });
  const reload = useCallback(() => setRound((n) => n + 1), []);
  useEffect(() => {
    let alive = true;
    const load = async () => {
      const data: AcademicData = {};
      const { historyReady } = await adminApi<{ historyReady: boolean }>("academics/state");
      for (const key of wanted.split(",") as ResourceKey[]) {
        data[key] = (await adminApi<{ results: AcademicRow[] }>(`academics/${key}`)).results;
        if (!alive) return;
      }
      setState({ wanted, data, error: null, historyReady });
    };
    load().catch((problem) => {
      const error = problem instanceof AdminApiError ? problem.message : "These records could not be loaded.";
      if (alive) setState({ wanted, data: null, error, historyReady: true });
    });
    return () => {
      alive = false;
    };
  }, [wanted, round]);
  return state.wanted === wanted ? { ...state, reload } : { data: null, error: null, historyReady: true, reload };
}

/* --- forms --- */

export type FormValues = Record<string, string | boolean>;

export function startValues(fields: FieldSpec[], row: AcademicRow | null): FormValues {
  return Object.fromEntries(
    fields.map(({ key, kind, options }) => {
      const value = row?.[key];
      if (kind === "yesno") return [key, value === true];
      if (kind === "subjects") return [key, ((value as number[] | undefined) ?? []).join(",")];
      if (kind === "timetable") return [key, JSON.stringify(value ?? [])];
      return [key, value === null || value === undefined ? (options?.[0].value ?? "") : String(value)];
    }),
  );
}

/** What the form says, in the types the server expects. */
export function toBody(fields: FieldSpec[], values: FormValues): Record<string, unknown> {
  return Object.fromEntries(
    fields.map(({ key, kind }) => {
      const value = values[key];
      if (typeof value === "boolean") return [key, value];
      if (kind === "subjects") return [key, value ? value.split(",").map(Number) : []];
      if (kind === "timetable") return [key, JSON.parse(value)];
      const text = value.trim();
      if (kind === "record" || kind === "number") {
        // Not a whole number: sent as text, so that the server names the problem.
        return [key, text === "" ? null : /^\d+$/.test(text) ? Number(text) : text];
      }
      if (kind === "date") return [key, text || null];
      return [key, text];
    }),
  );
}

export const codeFrom = (text: string, max = 40) =>
  text
    .normalize("NFKD")
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, "")
    .trim()
    .replace(/[\s-]+/g, "-")
    .slice(0, max)
    .replace(/-$/, "");

const dayText = (value: string) =>
  new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`));

const timesInWords = (times: ClassTime[]) =>
  times
    .map(({ day, startsAt, endsAt }) =>
      [DAYS.find((item) => item.value === day)?.label ?? day, startsAt && (endsAt ? `${startsAt} to ${endsAt}` : `from ${startsAt}`)]
        .filter(Boolean)
        .join(" "),
    )
    .join("; ");

/** A stored value in words, or "" when it is empty. */
export function inWords(field: FieldSpec, row: AcademicRow, data: AcademicData): string {
  const value = row[field.key];
  if (value === null || value === undefined || value === "" || value === false) return "";
  if (field.kind === "yesno") return "Yes";
  if (field.kind === "choice") return field.options?.find((option) => option.value === value)?.label ?? String(value);
  if (field.kind === "timetable") return timesInWords(value as ClassTime[]);
  if (field.kind === "subjects")
    return (value as number[]).map((id) => data[field.source!]?.find((item) => item.id === id)?.label ?? "").join("; ");
  if (field.kind === "record") return data[field.source!]?.find((item) => item.id === value)?.label ?? "";
  if (field.kind === "date") return dayText(String(value));
  if (field.kind === "amount") return `₹${value}`;
  return String(value);
}

/* --- history --- */

export type Version = {
  number: number;
  kind: "start" | "created" | "changed" | "deleted" | "restored";
  label: string;
  content: Record<string, unknown>;
  /** Names of linked records at that time. */
  names: Record<string, unknown>;
  changedFields: string[];
  restoredFrom: number | null;
  author: string | null;
  createdAt: string;
};
export type History = { exists: boolean; updatedAt: string | null; results: Version[] };
export type DeletedRecord = { id: number; label: string; number: number; deletedAt: string; deletedBy: string | null };

/** One value in words. A "decision" (shown, approved, place) is never restored. */
export type Line = { label: string; value: string; decision?: boolean };

/** Old versions of a course name one subject only. */
const subjectsThen = (names: Version["names"]) =>
  names.offeringIds ? Object.values(names.offeringIds).join("; ") : String(names.offeringId ?? "");

export function describeRecord(fields: FieldSpec[], gate?: RecordSpec["gate"]) {
  return ({ content, names }: Version): Line[] => {
    const row = content as AcademicRow;
    return [
      ...fields.map((field) => ({
        label: field.label,
        value:
          field.kind === "record"
            ? String(names[field.key] ?? "")
            : field.kind === "subjects"
              ? subjectsThen(names)
              : inWords(field, row, {}),
        decision: field.key === "isCurrent",
      })),
      ...(gate ? [{ label: "Approval", value: row[gate.key] ? gate.on : gate.off, decision: true }] : []),
      { label: "Visibility", value: row.isActive ? "In use" : "Hidden", decision: true },
      { label: "Place in the list", value: String(row.sortOrder), decision: true },
    ];
  };
}

/** Boards, subjects and combinations of a class, one line each.
 *
 * Versions from before the lists of a class say nothing about boards and
 * subjects. Restoring them leaves these as they are in `now`. */
export function describeOffer(version: Version, now?: Version): Line[] {
  const from = version.content.boards || !now ? version : now;
  const name = (kind: "boards" | "subjects", id: number, { names } = version) => (names as OfferNames)[kind][id] ?? "?";
  const list = (kind: "boards" | "subjects", key: "boardId" | "subjectId", one: string): Line[] => {
    const entries = (from.content[kind] ?? []) as ({ status: string } & Record<typeof key, number>)[];
    return [
      ...entries.map((entry) => ({ label: `${one} ${name(kind, entry[key], from)}`, value: statusLabel(entry.status) })),
      ...(entries.length > 1 ? [{ label: `Order of ${kind}`, value: entries.map((entry) => name(kind, entry[key], from)).join(", ") }] : []),
    ];
  };
  return [
    ...list("boards", "boardId", "Board"),
    ...list("subjects", "subjectId", "Subject"),
    ...(version.content.cells as OfferCell[]).map((cell) => ({
      label: `${name("subjects", cell.subjectId)}, ${name("boards", cell.boardId)}`,
      value: statusLabel(cell.status),
    })),
  ];
}

export function differences(before: Line[], after: Line[]) {
  const labels = [...new Set([...before, ...after].map((line) => line.label))];
  return labels
    .map((label) => {
      const was = before.find((line) => line.label === label);
      const is = after.find((line) => line.label === label);
      return { label, before: was?.value ?? "", after: is?.value ?? "", decision: (is ?? was)?.decision ?? false };
    })
    .filter((line) => line.before !== line.after);
}

/* --- what one class offers --- */

export type OfferCell = { boardId: number; subjectId: number; status: string };
type OfferNames = Record<"boards" | "subjects", Record<string, string>>;
export type Offer = {
  classLevelId: number;
  number: number;
  name: string;
  version: string;
  /** In the order of this class. Something that is missing is not entered yet. */
  boards: { boardId: number; status: string }[];
  subjects: { subjectId: number; status: string }[];
  cells: OfferCell[];
};
export const cellKey = (boardId: number, subjectId: number) => `${boardId}:${subjectId}`;

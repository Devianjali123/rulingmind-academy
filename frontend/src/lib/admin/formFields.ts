/**
 * The Admin form field manager (Form Field Manager FM-4): what the server sends
 * (GET /api/admin/cms/forms/<form>/fields/) and small helpers. The server checks
 * everything again on save (apps/cms/form_fields.py) and is the only authority.
 */

export type FieldType = "core" | "text" | "email" | "phone" | "number" | "select" | "textarea";

export type FieldChoice = { id: string; value: string; label: string; visible: boolean };

export type FieldItem = {
  id: string;
  field: string;
  type: FieldType;
  group: string;
  label: string;
  help: string;
  placeholder: string;
  required: boolean;
  minLength: number | null;
  maxLength: number | null;
  min: number | null;
  max: number | null;
  choices: FieldChoice[];
  visible: boolean;
};

export type CoreInfo = { field: string; label: string; part: string; optional: boolean; alwaysShown: boolean };

export type FieldRules = {
  maxExtra: number;
  maxChoices: number;
  textTotal: number;
  lengthLimit: { text: number; textarea: number };
  numberMin: number;
  numberMax: number;
  types: { value: Exclude<FieldType, "core">; label: string }[];
  keyHelp: string;
  choiceHelp: string;
  blockedHelp: string;
  studentContactHelp: string;
};

export type FieldManager = {
  form: string;
  title: string;
  mayEdit: boolean;
  rules: FieldRules;
  page: null | {
    id: number;
    title: string;
    path: string;
    lockVersion: number;
    inDraft: boolean;
    reviewState: string;
  };
  draft?: FieldItem[];
  draftIsDefault?: boolean;
  published?: FieldItem[] | null;
  parts?: { group: string; legend: string }[];
  core?: CoreInfo[];
  /** Published additional fields: key -> type and choice values, which never change. */
  locked?: Record<string, { type: string; choices: string[] }>;
};

export const isExtra = (item: Pick<FieldItem, "type">) => item.type !== "core";

/** Additional fields count toward the limit even when switched off (a published one is never removed). */
export const extraCount = (items: readonly FieldItem[]) => items.filter(isExtra).length;

/** The longest answer a text field allows (its own limit, or its type's). */
export function longestAnswer(item: FieldItem, rules: FieldRules): number {
  if (item.type !== "text" && item.type !== "textarea") return 0;
  const limit = rules.lengthLimit[item.type];
  return item.maxLength && item.maxLength >= 1 && item.maxLength <= limit ? item.maxLength : limit;
}

/** Characters that switched-on text fields allow together (owner decision S-A). */
export const textTotal = (items: readonly FieldItem[], rules: FieldRules) =>
  items.filter((item) => item.visible).reduce((sum, item) => sum + longestAnswer(item, rules), 0);

/** A new list-item id (lowercase letters, numbers and -, as the server requires). */
export function newId(prefix: string, taken: ReadonlySet<string>): string {
  for (let n = 1; ; n += 1) {
    const id = `${prefix}-${n}`;
    if (!taken.has(id)) return id;
  }
}

export function blankExtra(id: string, field: string, group: string): FieldItem {
  return {
    id,
    field,
    type: "text",
    group,
    label: "",
    help: "",
    placeholder: "",
    required: false,
    minLength: null,
    maxLength: 100,
    min: null,
    max: null,
    choices: [],
    visible: true,
  };
}

/**
 * What a draft list changes compared with an earlier one (for the field manager and
 * the review screen). Names only; an absent list is the form as built in code.
 */
export function fieldChanges(before: readonly FieldItem[] | null | undefined, after: readonly FieldItem[]): string[] {
  const old = new Map((before ?? []).map((item) => [item.field, item]));
  const now = new Map(after.map((item) => [item.field, item]));
  const name = (item: FieldItem) => (isExtra(item) ? item.label || item.field : item.field);
  const changes: string[] = [];
  for (const item of after) {
    const was = old.get(item.field);
    if (!was) {
      if (isExtra(item)) changes.push(`New field: ${name(item)}${item.visible ? "" : " (switched off)"}`);
      else if (!item.visible) changes.push(`Switched off: ${name(item)}`);
      continue;
    }
    if (was.visible !== item.visible) changes.push(`${item.visible ? "Switched on" : "Switched off"}: ${name(item)}`);
    if (isExtra(item)) {
      if (was.required !== item.required) changes.push(`${item.required ? "Now required" : "Now optional"}: ${name(item)}`);
      const settings = ["label", "help", "placeholder", "minLength", "maxLength", "min", "max", "group"] as const;
      if (settings.some((key) => was[key] !== item[key]) || JSON.stringify(was.choices) !== JSON.stringify(item.choices)) {
        changes.push(`Changed: ${name(item)}`);
      }
    }
  }
  for (const item of before ?? []) {
    if (!now.has(item.field) && isExtra(item)) changes.push(`Removed: ${name(item)}`);
  }
  const order = (items: readonly FieldItem[]) => items.map((item) => item.field).filter((key) => old.has(key) && now.has(key));
  if ((before ?? []).length && order(before ?? []).join() !== order(after).join()) changes.push("The order of the fields changed");
  return changes;
}

/** Problems from the server, by field-list position ("…fields[3].label" -> 3, "label"). */
export function problemsByItem(errors: { path: string; message: string }[]) {
  const byItem = new Map<number, { key: string; message: string }[]>();
  const general: string[] = [];
  for (const error of errors) {
    const match = /\.fields\[(\d+)\](?:\.(.+))?$/.exec(error.path);
    if (!match) {
      general.push(error.message);
      continue;
    }
    const index = Number(match[1]);
    byItem.set(index, [...(byItem.get(index) ?? []), { key: match[2] ?? "", message: error.message }]);
  }
  return { byItem, general };
}

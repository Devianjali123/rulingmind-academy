import type { FormCopy, FormOption } from "@/content/forms";

import type { FormField, FormKind } from "./definitions";

/**
 * Where the choices of each drop-down come from.
 *
 * - Board, subject and course: only the academic records, through
 *   GET /api/forms/options/, for the chosen class. Never from this website.
 * - Contact topic, callback time and callback topic: the lists managed in the
 *   CMS, also through that address. The website's own copy is shown only while
 *   the form is closed.
 * - Class and "I am": fixed in code; the wording is content.
 */
export type Choice = { value: string; label: string };

/** A published additional field (Form Field Manager), as the server sends it. */
export type ExtraType = "text" | "email" | "phone" | "number" | "select" | "textarea";
export type PublishedExtra = {
  field: string;
  type: ExtraType;
  group: string;
  label: string;
  help: string;
  placeholder: string;
  required: boolean;
  minLength: number | null;
  maxLength: number | null;
  min: number | null;
  max: number | null;
  choices?: Choice[];
};
/** The published field list of a form: shown fields in order, and the additional ones. */
export type PublishedFields = { fieldSet: string; order: string[]; extras: PublishedExtra[] };

export type FormOptions = {
  contactTopics: Choice[];
  callbackTimes: Choice[];
  callbackTopics: Choice[];
  /** Class number -> choices ("Not sure yet" included). */
  boards: Record<string, Choice[]>;
  subjects: Record<string, Choice[]>;
  courses: Choice[];
  /** Course -> the classes it covers. A choice that is not listed fits every class. */
  courseClasses: Record<string, number[]>;
  /** Form -> its published field list (Form Field Manager). A form left out is as built in code. */
  fields?: Partial<Record<FormKind, PublishedFields>>;
};

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isChoices = (value: unknown): value is Choice[] =>
  Array.isArray(value) &&
  value.every((item) => isObject(item) && typeof item.value === "string" && typeof item.label === "string");
const isMapOf = (value: unknown, check: (item: unknown) => boolean) =>
  isObject(value) && Object.values(value).every(check);

const EXTRA_TYPES: readonly string[] = ["text", "email", "phone", "number", "select", "textarea"];
const isText = (value: unknown) => typeof value === "string";
const isWhole = (value: unknown) => value === null || (typeof value === "number" && Number.isInteger(value));
const isExtra = (value: unknown) =>
  isObject(value) &&
  typeof value.field === "string" &&
  /^x_[a-z0-9_]{1,30}$/.test(value.field) &&
  typeof value.type === "string" &&
  EXTRA_TYPES.includes(value.type) &&
  [value.group, value.label].every(isText) &&
  [value.help, value.placeholder].every((item) => item === null || isText(item)) &&
  typeof value.required === "boolean" &&
  [value.minLength, value.maxLength, value.min, value.max].every(isWhole) &&
  (value.type === "select" ? isChoices(value.choices) && value.choices.length > 0 : value.choices === undefined);
const isFieldList = (value: unknown) =>
  isObject(value) &&
  typeof value.fieldSet === "string" &&
  Array.isArray(value.order) &&
  value.order.every(isText) &&
  Array.isArray(value.extras) &&
  value.extras.every(isExtra);

/** The answer of /api/forms/options/, or null when it is not usable (the form then stays closed). */
export function readOptions(body: unknown): FormOptions | null {
  if (!isObject(body) || body.enabled !== true) return null;
  const complete =
    [body.contactTopics, body.callbackTimes, body.callbackTopics, body.courses].every(isChoices) &&
    isMapOf(body.boards, isChoices) &&
    isMapOf(body.subjects, isChoices) &&
    isMapOf(body.courseClasses, (item) => Array.isArray(item) && item.every((n) => typeof n === "number")) &&
    (body.fields === undefined || isMapOf(body.fields, isFieldList));
  return complete ? (body as FormOptions) : null;
}

const MANAGED: Partial<Record<FormKind, Record<string, "contactTopics" | "callbackTimes" | "callbackTopics">>> = {
  contact: { category: "contactTopics" },
  "callback-request": { preferred_time: "callbackTimes", topic: "callbackTopics" },
};

const asOptions = (choices: readonly Choice[]): FormOption[] =>
  choices.map(({ value, label }, order) => ({ value, label, order, published: true }));

export function choicesFor(
  field: FormField,
  copy: FormCopy,
  options: FormOptions | null,
  classNumber: string,
): readonly FormOption[] {
  if (field.kind === "records") {
    if (!options) return [];
    if (field.name === "course") {
      return asOptions(
        options.courses.filter(({ value }) => {
          const classes = options.courseClasses[value];
          return !classNumber || !classes || classes.includes(Number(classNumber));
        }),
      );
    }
    return asOptions((field.name === "board" ? options.boards : options.subjects)[classNumber] ?? []);
  }
  const managed = MANAGED[copy.id]?.[field.name];
  if (managed && options) return asOptions(options[managed]);
  return copy.options[field.name] ?? [];
}

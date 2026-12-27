/**
 * The wording of a form section of the CMS, in the shape the forms use
 * (Phase 2D C2). One mapping for the public website in CMS mode and for the
 * Admin Console preview, so the two cannot differ.
 *
 * Only words come from the CMS. Which fields exist, their order, which are
 * required, their lengths and formats, and the choice values all stay in code
 * (components/forms/definitions.ts, content/forms.ts) and on the server.
 *
 * The form's own parts, the field wording and the fixed choices (Class 6-12,
 * "I am") are always shown: hiding them is refused by the CMS, and the mapping
 * ignores hiding as well. A wording the form needs but the section lacks is
 * reported in `missing`; the public website then does not show the form.
 */
import { FORM_PARTS, type FormKind } from "@/components/forms/definitions";
import { forms, type FieldText as CodeFieldText, type FormCopy, type FormOption, type FormText, type FormWording } from "@/content/forms";

import type { Entry, IconValue, LinkValue } from "./document";

export type FieldText = Entry & { field: string; label: string; help: string; placeholder: string };
export type Choice = Entry & { value: string; label: string };

/** Every message of a form section (backend: apps/cms/form_wording.py, MESSAGES). */
export type FormMessages = Record<
  | "required"
  | "optional"
  | "errorSummary"
  | "submitting"
  | "loadingTitle"
  | "loadingText"
  | "closedTitle"
  | "closedText"
  | "unavailableTitle"
  | "unavailableText"
  | "errorInvalid"
  | "errorRejected"
  | "errorRateLimited"
  | "errorForbidden"
  | "errorTooLarge"
  | "errorDisabled"
  | "errorGeneral"
  | "errorNetwork"
  | "invalidName"
  | "invalidMobile"
  | "invalidEmail"
  | "invalidChoice"
  | "invalidMessageRange"
  | "invalidMessageMax"
  | "privacyLabel"
  | "privacyLinkLabel"
  | "privacyRequired"
  | "spamFieldLabel",
  string
>;

/** The content of a "form_section" (backend: apps/cms/library.py). */
export type FormContent = {
  form: FormKind;
  eyebrow: string;
  heading: string;
  intro: string;
  asideHeading: string;
  asideText: string;
  points: (Entry & { icon: IconValue; title: string; text: string })[];
  asideLink: LinkValue;
  formIntro: string;
  minorNote: string;
  groups: (Entry & { group: string; legend: string; description: string })[];
  fieldText: FieldText[];
  options: (Entry & { field: string; value: string; label: string })[];
  /** Choice lists managed in the CMS, one per drop-down. */
  contactTopics?: Choice[];
  callbackTimes?: Choice[];
  callbackTopics?: Choice[];
  classNotice?: string;
  noGuarantee: string;
  submitLabel: string;
  successTitle: string;
  successText: string;
  successAgain: string;
  messages: Partial<FormMessages>;
  privacyLink: LinkValue;
};

/** The CMS-managed list behind a drop-down, if it has one. */
export const MANAGED_LISTS: Partial<Record<FormKind, Record<string, "contactTopics" | "callbackTimes" | "callbackTopics">>> = {
  contact: { category: "contactTopics" },
  "callback-request": { preferred_time: "callbackTimes", topic: "callbackTopics" },
};
/** Choices fixed in code whose wording is edited (backend: FIXED_CHOICE_FIELDS). */
const FIXED_CHOICES = ["student_class", "role"] as const;

/** Messages that may be empty. Every other one is needed by the form. */
const OPTIONAL_MESSAGES = new Set<keyof FormMessages>(["loadingText", "closedText", "unavailableText", "privacyLinkLabel"]);
const ERRORS: Record<string, keyof FormMessages> = {
  invalid: "errorInvalid",
  rejected: "errorRejected",
  rate_limited: "errorRateLimited",
  forbidden: "errorForbidden",
  too_large: "errorTooLarge",
  disabled: "errorDisabled",
  error: "errorGeneral",
  network: "errorNetwork",
};
const MESSAGE_KEYS: (keyof FormMessages)[] = [
  "required",
  "optional",
  "errorSummary",
  "submitting",
  "loadingTitle",
  "loadingText",
  "closedTitle",
  "closedText",
  "unavailableTitle",
  "unavailableText",
  ...Object.values(ERRORS),
  "invalidName",
  "invalidMobile",
  "invalidEmail",
  "invalidChoice",
  "invalidMessageRange",
  "invalidMessageMax",
  "privacyLabel",
  "privacyLinkLabel",
  "privacyRequired",
  "spamFieldLabel",
];

export type FormWordingResult = {
  wording: FormWording;
  /** Wording the form needs but the section lacks (empty when complete). */
  missing: string[];
};

const optional = (text: string | undefined) => (text ? text : undefined);

export function formWordingFromCms(content: FormContent): FormWordingResult {
  const form = content.form;
  const missing: string[] = [];
  const need = (value: string | undefined, what: string) => {
    if (!value) missing.push(what);
    return value ?? "";
  };
  const code = forms[form];
  const parts = FORM_PARTS[form];

  // Parts of the form: all of them, in the order of the code.
  const groups = Object.keys(parts).map((id, order) => {
    const found = content.groups?.find((group) => group.group === id);
    return {
      id,
      legend: need(found?.legend, `part “${id}”`),
      description: found?.description ?? "",
      order,
      published: true,
    };
  });

  // Every field of every part needs its label.
  const fields: Record<string, CodeFieldText> = {};
  for (const field of Object.values(parts).flat()) {
    const found = content.fieldText?.find((item) => item.field === field.name);
    fields[field.name] = {
      label: need(found?.label, `label of “${field.name}”`) || field.name,
      help: optional(found?.help),
      placeholder: optional(found?.placeholder),
    };
  }

  // Fixed choices: every value of the code, worded by the CMS, always shown.
  const options: Record<string, FormOption[]> = {};
  for (const name of FIXED_CHOICES) {
    const values = code.options[name];
    if (!values) continue;
    options[name] = values.map(({ value }, order) => {
      const found = content.options?.find((option) => option.field === name && option.value === value);
      return { value, label: need(found?.label, `choice “${name}=${value}”`) || value, order, published: true };
    });
  }
  // Managed lists: the CMS's own list (shown while the form is closed; an open
  // form takes the published lists from the server).
  for (const [name, list] of Object.entries(MANAGED_LISTS[form] ?? {})) {
    options[name] = (content[list] ?? []).map(({ value, label, visible }, order) => ({
      value,
      label,
      order,
      published: visible !== false,
    }));
  }

  const copy: FormCopy = {
    draft: true,
    id: form,
    intro: content.formIntro ?? "",
    minorNote: content.minorNote ?? "",
    groups,
    fields,
    options,
    classNotice: optional(content.classNotice),
    noGuarantee: optional(content.noGuarantee),
    submit: need(content.submitLabel, "submit button"),
    success: {
      title: need(content.successTitle, "success title"),
      text: need(content.successText, "success text"),
      again: need(content.successAgain, "button to send another"),
    },
  };

  const messages = content.messages ?? {};
  const m = Object.fromEntries(
    MESSAGE_KEYS.map((key) => [key, OPTIONAL_MESSAGES.has(key) ? (messages[key] ?? "") : need(messages[key], `message “${key}”`)]),
  ) as FormMessages;
  const privacyLink = content.privacyLink ?? { label: "", href: "", newTab: false };
  const text: FormText = {
    requiredMark: m.required,
    optionalMark: m.optional,
    errorSummaryTitle: m.errorSummary,
    submitting: m.submitting,
    states: {
      loading: { title: m.loadingTitle, text: m.loadingText },
      disabled: { title: m.closedTitle, text: m.closedText },
      unavailable: { title: m.unavailableTitle, text: m.unavailableText },
    },
    errors: Object.fromEntries(Object.entries(ERRORS).map(([error, key]) => [error, m[key]])),
    privacy: {
      label: m.privacyLabel,
      linkLabel: need(messages.privacyLinkLabel || privacyLink.label, "privacy link text"),
      href: need(privacyLink.href, "privacy link address"),
      required: m.privacyRequired,
    },
    honeypotLabel: m.spamFieldLabel,
    validation: {
      name: m.invalidName,
      mobile: m.invalidMobile,
      email: m.invalidEmail,
      select: m.invalidChoice,
      messageRange: m.invalidMessageRange,
      messageMax: m.invalidMessageMax,
    },
  };
  return { wording: { copy, text }, missing: [...new Set(missing)] };
}

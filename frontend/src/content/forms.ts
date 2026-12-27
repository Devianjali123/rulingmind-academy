/**
 * Wording of the six public forms (Batch 2D; six forms since Stage 4A-5). ALL DRAFT.
 *
 * - The same words as the CMS drafts of the form pages (a backend test compares
 *   them). Fields and rules: components/forms/definitions.ts.
 * - Option `value`s must match the Django API (apps/enquiries). Board, subject
 *   and course are NOT here: they come from the academic records through
 *   GET /api/forms/options/ once the forms are switched on.
 * - Topics and callback times are the starting lists, shown while a form is
 *   closed; an open form uses the published CMS lists from the same address.
 * - The programme is always worked out from the class (the server does it
 *   again and never trusts input).
 * - Live submissions are controlled by the backend (ACADEMY_FORMS_ENABLED,
 *   off by default). While off, the forms are shown read-only with a notice.
 * - `minorNote` is empty on the four newer forms: no child or guardian consent
 *   wording exists until the owner approves it.
 */
import type { FormKind } from "@/components/forms/definitions";
import { allClassLevels } from "@/content/academics";
import type { Visibility } from "@/content/types";

export type FormOption = Visibility & { value: string; label: string };

export type FieldText = {
  label: string;
  help?: string;
  placeholder?: string;
};

export type FormCopy = {
  draft: boolean;
  id: FormKind;
  /** Line above the form; empty = none. */
  intro: string;
  minorNote: string;
  /** Parts of the form; ids are fixed in definitions.ts. */
  groups: readonly (Visibility & { id: string; legend: string; description: string })[];
  fields: Readonly<Record<string, FieldText>>;
  /** Wording of the choices fixed in code, and starting lists of the CMS-managed ones. */
  options: Readonly<Record<string, readonly FormOption[]>>;
  /** Shown when a class is selected. {class}, {programme} and {range} are replaced. */
  classNotice?: string;
  noGuarantee?: string;
  submit: string;
  success: { title: string; text: string; again: string };
};

export const formCommon = {
  requiredMark: "Required",
  optionalMark: "optional",
  errorSummaryTitle: "Please check the highlighted fields.",
  submitting: "Sending…",
  states: {
    loading: { title: "Checking form availability…", text: "" },
    disabled: {
      title: "Online submissions are not open yet",
      text: "This form will be switched on after the privacy notice is approved. Nothing you type here is sent or stored.",
    },
    unavailable: {
      title: "The form is temporarily unavailable",
      text: "Please try again later. Nothing has been sent.",
    },
  },
  errors: {
    invalid: "Please check the highlighted fields.",
    rejected: "Your submission could not be accepted. Please reload the page and try again.",
    rate_limited: "Too many submissions from your connection. Please wait a while and try again.",
    forbidden: "Your submission could not be accepted. Please reload the page and try again.",
    too_large: "Your message is too long. Please shorten it and try again.",
    disabled: "Online submissions are not open yet. Nothing has been sent.",
    error: "Something went wrong and your submission was not saved. Please try again later.",
    network: "We could not reach the server. Nothing has been sent. Please try again.",
  } as Record<string, string>,
  privacy: {
    label: "I have read the privacy notice and agree that the Academy may use these details to reply.",
    linkLabel: "Read the privacy notice",
    href: "/privacy-policy#form-privacy",
    required: "Please confirm that you have read the privacy notice.",
  },
  /** Visually hidden anti-spam field; people never see or fill it. */
  honeypotLabel: "Leave this field empty",
  validation: {
    name: "Enter a name (2–100 letters).",
    mobile: "Enter a valid 10-digit Indian mobile number.",
    email: "Enter a valid email address.",
    select: "Select an option.",
    /** Message with a minimum length. {min} and {max} are replaced. */
    messageRange: "Write between {min} and {max} characters.",
    /** Message with no minimum. {max} is replaced. */
    messageMax: "Use no more than {max} characters.",
  },
} as const satisfies FormText;

/**
 * Words used by every form (marks, states, errors, privacy tick-box, field
 * messages). The code copy is `formCommon`; in CMS mode the same shape is built
 * from the published form section (lib/cms/formWording.ts).
 */
export type FormText = {
  requiredMark: string;
  optionalMark: string;
  errorSummaryTitle: string;
  submitting: string;
  states: Record<"loading" | "disabled" | "unavailable", { title: string; text: string }>;
  errors: Record<string, string>;
  privacy: { label: string; linkLabel: string; href: string; required: string };
  honeypotLabel: string;
  validation: {
    name: string;
    mobile: string;
    email: string;
    select: string;
    messageRange: string;
    messageMax: string;
  };
};

/** Everything a form shows: its own wording and the common words. */
export type FormWording = { copy: FormCopy; text: FormText };

/** Replaces each {name} in a text by its value. */
export function fillText(template: string, values: Readonly<Record<string, string | number>>): string {
  return template.replace(/\{(\w+)\}/g, (whole, name: string) => (name in values ? String(values[name]) : whole));
}

/** The message shown when a message is too short or too long. */
export function messageProblem(text: FormText, min: number, max: number): string {
  return fillText(min > 0 ? text.validation.messageRange : text.validation.messageMax, { min, max });
}

const list = (choices: readonly (readonly [value: string, label: string])[]): FormOption[] =>
  choices.map(([value, label], index) => ({ value, label, order: index + 1, published: true }));
const parts = (groups: readonly (readonly [id: string, legend: string, description?: string])[]) =>
  groups.map(([id, legend, description = ""], index) => ({
    id,
    legend,
    description,
    order: index + 1,
    published: true,
  }));

const classOptions = list(
  allClassLevels.map((level) => [String(level.number), `Class ${level.number} · ${level.programmeName}`] as const),
);
const roleOptions = list([
  ["parent_guardian", "Parent/Guardian"],
  ["student_adult", "Student (18 or older)"],
  ["other", "Other"],
]);

/** Fields worded the same on several forms. */
const shared = {
  mobile: { label: "Mobile number", help: "10-digit Indian mobile number.", placeholder: "98765 43210" },
  email: { label: "Email address" },
  student_class: { label: "Class", placeholder: "Select a class" },
  programme: { label: "Programme", help: "Set automatically from the class." },
  board: { label: "Board", placeholder: "Select a board" },
  subject: { label: "Subject", placeholder: "Select a subject" },
  message: { label: "Message", help: "Up to 1000 characters." },
  longMessage: { label: "Message", help: "Between 10 and 2000 characters." },
} satisfies Record<string, FieldText>;

const classNotice = "Class {class} is part of the {programme} programme ({range}).";
const noGuarantee = "Sending an enquiry does not reserve a place or guarantee admission or enrolment.";
/** After sending, on the four newer forms. */
const requestReceived = (title: string) => ({
  title,
  text: "Your reference is {reference}. Please keep it if you contact the Academy about this request.",
  again: "Send another request",
});

/** Parent Enquiry (/enquiry). */
export const enquiryForm = {
  draft: true,
  id: "enquiry",
  intro: "For parents and guardians. Fields marked Required must be completed.",
  minorNote:
    "If you are a student under 18, please ask a parent or guardian to complete this form. Students are not asked for their own contact details.",
  noGuarantee,
  groups: parts([
    ["parent", "Parent/Guardian details", "The contact for students under 18."],
    ["student", "Student and programme details", "The programme is set from the class."],
  ]),
  fields: {
    parent_name: { label: "Parent/Guardian name" },
    mobile: shared.mobile,
    email: shared.email,
    student_name: { label: "Student's name" },
    student_class: shared.student_class,
    programme: shared.programme,
    board: shared.board,
    subject: shared.subject,
    message: shared.message,
  },
  options: { student_class: classOptions },
  classNotice,
  submit: "Send enquiry",
  success: {
    title: "Thank you. Your enquiry has been received.",
    text: "Your reference is {reference}. Please keep it if you contact the Academy about this enquiry. Sending an enquiry does not reserve a place.",
    again: "Send another enquiry",
  },
} as const satisfies FormCopy;

/** General Contact (/contact). */
export const contactForm = {
  draft: true,
  id: "contact",
  intro: "Fields marked Required must be completed.",
  minorNote: "Students under 18: please ask a parent or guardian to contact the Academy.",
  groups: parts([
    ["details", "Your details", "So the Academy can reply."],
    ["message", "Your message", "Choose a subject and write your question."],
  ]),
  fields: {
    name: { label: "Your name" },
    role: { label: "I am contacting as" },
    email: shared.email,
    mobile: { label: "Mobile number", help: "10-digit Indian mobile number." },
    category: { label: "Subject", placeholder: "Select a subject" },
    message: shared.longMessage,
  },
  options: {
    role: roleOptions,
    category: list([
      ["general", "General question"],
      ["admissions", "Admissions"],
      ["programmes", "Programmes and subjects"],
      ["learning_portal", "Learning portal / Student Login"],
      ["privacy", "Privacy request (correction or deletion)"],
      ["other", "Other"],
    ]),
  },
  submit: "Send message",
  success: {
    title: "Thank you. Your message has been received.",
    text: "Your reference is {reference}. Please keep it if you contact the Academy about this message.",
    again: "Send another message",
  },
} as const satisfies FormCopy;

/** Student Enquiry (/enquiry/student): asks for the parent or guardian's contact details, never the student's. */
export const studentForm = {
  draft: true,
  id: "student-enquiry",
  intro: "",
  minorNote: "",
  noGuarantee,
  groups: parts([
    ["student", "Student details"],
    ["guardian", "Parent/Guardian contact details"],
  ]),
  fields: {
    student_name: { label: "Student's name" },
    student_class: shared.student_class,
    programme: shared.programme,
    board: shared.board,
    subject: shared.subject,
    message: shared.message,
    guardian_name: { label: "Parent/Guardian name" },
    guardian_mobile: { ...shared.mobile, label: "Parent/Guardian mobile number" },
    guardian_email: { label: "Parent/Guardian email address" },
  },
  options: { student_class: classOptions },
  classNotice,
  submit: "Send enquiry",
  success: requestReceived("Thank you. Your enquiry has been received."),
} as const satisfies FormCopy;

/** Course Enquiry (/enquiry/course). */
export const courseForm = {
  draft: true,
  id: "course-enquiry",
  intro: "",
  minorNote: "",
  noGuarantee,
  groups: parts([
    ["details", "Your details"],
    ["course", "Course details"],
  ]),
  fields: {
    name: { label: "Your name" },
    role: { label: "I am" },
    mobile: shared.mobile,
    email: shared.email,
    course: { label: "Course" },
    student_class: shared.student_class,
    programme: shared.programme,
    message: shared.message,
  },
  options: { role: roleOptions, student_class: classOptions },
  classNotice,
  submit: "Send enquiry",
  success: requestReceived("Thank you. Your enquiry has been received."),
} as const satisfies FormCopy;

/** Class Enquiry (/enquiry/class). */
export const classForm = {
  draft: true,
  id: "class-enquiry",
  intro: "",
  minorNote: "",
  noGuarantee,
  groups: parts([
    ["details", "Your details"],
    ["class", "Class details"],
  ]),
  fields: {
    name: { label: "Your name" },
    role: { label: "I am" },
    mobile: shared.mobile,
    email: shared.email,
    student_class: shared.student_class,
    programme: shared.programme,
    board: shared.board,
    message: shared.longMessage,
  },
  options: { role: roleOptions, student_class: classOptions },
  classNotice,
  submit: "Send enquiry",
  success: requestReceived("Thank you. Your enquiry has been received."),
} as const satisfies FormCopy;

/** Callback Request (/callback-request). */
export const callbackForm = {
  draft: true,
  id: "callback-request",
  intro: "",
  minorNote: "",
  noGuarantee,
  groups: parts([
    ["details", "Your details"],
    ["call", "About the call"],
  ]),
  fields: {
    name: { label: "Your name" },
    mobile: shared.mobile,
    preferred_time: { label: "Preferred time for a call" },
    student_class: shared.student_class,
    programme: shared.programme,
    topic: { label: "Topic" },
  },
  options: {
    student_class: classOptions,
    preferred_time: list([
      ["morning", "Morning"],
      ["afternoon", "Afternoon"],
      ["evening", "Evening"],
      ["any_time", "Any time"],
    ]),
    topic: list([
      ["general", "General question"],
      ["admissions", "Admissions"],
      ["programmes", "Programmes and subjects"],
      ["other", "Other"],
    ]),
  },
  classNotice,
  submit: "Request a callback",
  success: requestReceived("Thank you. Your callback request has been received."),
} as const satisfies FormCopy;

export const forms: Record<FormKind, FormCopy> = {
  contact: contactForm,
  "student-enquiry": studentForm,
  enquiry: enquiryForm,
  "course-enquiry": courseForm,
  "class-enquiry": classForm,
  "callback-request": callbackForm,
};

/** The website's own wording of a form (switch OFF, and outside CMS pages). */
export function codeWording(form: FormKind): FormWording {
  return { copy: forms[form], text: formCommon };
}

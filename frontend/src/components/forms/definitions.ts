/**
 * The fields of the six public forms: which exist, in what order, of which
 * kind and whether they are required. Fixed in code and matched to the Django
 * form API (apps/enquiries/serializers.py); only the words around them are
 * content. The CMS page preview draws the forms from this same list.
 */
export type FormKind =
  "contact" | "student-enquiry" | "enquiry" | "course-enquiry" | "class-enquiry" | "callback-request";

/**
 * select / radio: choices fixed in code or managed in the CMS;
 * records: board, subject and course, from the academic records;
 * derived: shown only, never sent (the server works it out from the class).
 */
export type FieldKind = "text" | "select" | "radio" | "area" | "derived" | "records";
/** What a text field holds; decides its check, keyboard and length. */
export type TextType = "name" | "mobile" | "email";

export type FormField = {
  name: string;
  kind: FieldKind;
  type?: TextType;
  required?: boolean;
  wide?: boolean;
  /** Browser autofill. "off" for other people's details, so nobody's own details land there. */
  autoComplete?: string;
  /** Message length, the same limits as the server. */
  min?: number;
  max?: number;
};

const LONG_MESSAGE = { required: true, min: 10, max: 2000 };

const fullName: FormField = { name: "name", kind: "text", type: "name", required: true, wide: true, autoComplete: "name" };
const role: FormField = { name: "role", kind: "radio", required: true, wide: true };
const mobile: FormField = { name: "mobile", kind: "text", type: "mobile", required: true, autoComplete: "tel-national" };
const email: FormField = { name: "email", kind: "text", type: "email", autoComplete: "email" };
const studentClass: FormField = { name: "student_class", kind: "select" };
const programme: FormField = { name: "programme", kind: "derived" };
const message: FormField = { name: "message", kind: "area", wide: true, min: 0, max: 1000 };

/** form -> part of the form -> its fields, in order. */
export const FORM_PARTS: Record<FormKind, Record<string, readonly FormField[]>> = {
  contact: {
    details: [fullName, role, { ...email, required: true }, { ...mobile, required: false }],
    message: [
      { name: "category", kind: "select", required: true, wide: true },
      { ...message, ...LONG_MESSAGE },
    ],
  },
  "student-enquiry": {
    student: [
      { ...fullName, name: "student_name", autoComplete: "off" },
      { ...studentClass, required: true },
      programme,
      { name: "board", kind: "records" },
      { name: "subject", kind: "records" },
      message,
    ],
    guardian: [
      { ...fullName, name: "guardian_name", autoComplete: "off" },
      { ...mobile, name: "guardian_mobile", autoComplete: "off" },
      { ...email, name: "guardian_email", autoComplete: "off" },
    ],
  },
  enquiry: {
    parent: [{ ...fullName, name: "parent_name" }, mobile, email],
    student: [
      { ...fullName, name: "student_name", required: false, autoComplete: "off" },
      { ...studentClass, required: true },
      programme,
      { name: "board", kind: "records", required: true },
      { name: "subject", kind: "records", required: true },
      message,
    ],
  },
  "course-enquiry": {
    details: [fullName, role, mobile, email],
    course: [{ name: "course", kind: "records", required: true, wide: true }, studentClass, programme, message],
  },
  "class-enquiry": {
    details: [fullName, role, mobile, email],
    class: [
      { ...studentClass, required: true },
      programme,
      { name: "board", kind: "records", wide: true },
      { ...message, ...LONG_MESSAGE },
    ],
  },
  "callback-request": {
    details: [fullName, mobile],
    call: [
      { name: "preferred_time", kind: "select", required: true, wide: true },
      studentClass,
      programme,
      { name: "topic", kind: "select", wide: true },
    ],
  },
};

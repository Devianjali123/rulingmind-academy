/**
 * The four newer form pages (Stage 4A-5) - wording around the forms. ALL DRAFT.
 *
 * /enquiry/student, /enquiry/course, /enquiry/class and /callback-request.
 * The forms themselves are in content/forms.ts. Their CMS drafts hold only the
 * form section so far: the hero below is website wording until the site reads
 * its pages from the CMS (Phase 2D). The side panel and closing band reuse the
 * wording of /enquiry.
 *
 * No child or guardian consent wording here: the owner decides on it first.
 */
import type { FormKind } from "@/components/forms/definitions";
import { visible } from "@/content/academics";
import { enquiryPage } from "@/content/pages/enquiry";
import type { CmsCta, CmsHero, IllustrationName } from "@/content/types";

export type FormPageContent = {
  form: FormKind;
  meta: { title: string };
  breadcrumbs: readonly { label: string; href?: string }[];
  hero: CmsHero;
  /** Heading of the form section (the same as in the CMS draft). */
  heading: string;
  asideHeading: string;
  points: typeof enquiryPoints;
  privacyLink: { label: string; href: string };
  cta: CmsCta;
};

const enquirySection = enquiryPage.sections.form;
/** "For parents and guardians" belongs to the Parent Enquiry only. */
const enquiryPoints = visible(enquirySection.points).filter((point) => point.icon !== "users");

function formPage(
  form: FormKind,
  title: string,
  heroTitle: string,
  heading: string,
  intro: string,
  illustration: IllustrationName,
  highlights: readonly string[],
): FormPageContent {
  return {
    form,
    meta: { title },
    breadcrumbs: [{ label: "Home", href: "/" }, { label: title }],
    hero: {
      draft: true,
      eyebrow: form === "callback-request" ? "Contact" : "Enquiry",
      title: heroTitle,
      intro,
      image: { illustration, alt: "" },
      pattern: "waves",
      highlights,
      links: [
        { label: "Go to the form", href: `#${form}-form`, order: 1, published: true },
        { label: "See the programmes", href: "/programmes", order: 2, published: true },
      ],
    },
    heading,
    asideHeading: enquirySection.asideHeading,
    points: enquiryPoints,
    privacyLink: enquirySection.privacyLink,
    cta: enquiryPage.cta,
  };
}

export const studentEnquiryPage = formPage(
  "student-enquiry",
  "Student enquiry",
  "Send a student enquiry",
  "Student enquiry",
  "Ask about any class from 6 to 12. The form asks for the contact details of a parent or guardian, not the student's own.",
  "admissions",
  ["Classes 6–12", "Parent or guardian contact", "No place reserved"],
);

export const courseEnquiryPage = formPage(
  "course-enquiry",
  "Course enquiry",
  "Ask about a course",
  "Course enquiry",
  "If you are not sure which course, choose “Not sure yet”.",
  "programmes",
  ["Classes 6–12", "No place reserved"],
);

export const classEnquiryPage = formPage(
  "class-enquiry",
  "Class enquiry",
  "Ask about a class",
  "Class enquiry",
  "Any class from 6 to 12: Foundation, Excel and Aspire.",
  "teaching",
  ["Classes 6–12", "No place reserved"],
);

export const callbackPage = formPage(
  "callback-request",
  "Callback request",
  "Callback request",
  "Request a callback",
  "Leave a name, a mobile number and the time of day you prefer for a call.",
  "contact",
  ["Classes 6–12", "No place reserved"],
);

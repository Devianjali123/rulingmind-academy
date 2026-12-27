/**
 * Privacy Policy and Terms: PLACEHOLDERS for the final texts. Batch 2D adds
 * a DRAFT privacy notice for the forms (privacy-policy.draftNotice), clearly
 * badged as awaiting approval.
 * No legal terms are written here and no legal compliance is claimed.
 * Real texts must come from management and legal review.
 */
export type LegalPageId = "privacy-policy" | "terms";

export type LegalSection = {
  id: string;
  heading: string;
  paragraphs?: readonly string[];
  items?: readonly string[];
  /** "awaiting" = the decision has not been made; shown with a label. */
  status?: "awaiting";
  order: number;
  published: boolean;
};

export type DraftNotice = {
  /** Anchor used by the forms' privacy links (#form-privacy). */
  id: string;
  badge: string;
  heading: string;
  intro: string;
  /** Must match ACADEMY_PRIVACY_NOTICE_VERSION on the backend. */
  version: string;
  versionLabel: string;
  awaitingLabel: string;
  sections: readonly LegalSection[];
};

export const legalPages: Record<
  LegalPageId,
  {
    title: string;
    eyebrow: string;
    intro: string;
    pendingTitle: string;
    pendingText: string;
    draftNotice?: DraftNotice;
    /** Related pages shown at the end (CMS-ready). */
    related: {
      heading: string;
      links: readonly { label: string; text: string; href: string; order: number; published: boolean }[];
    };
  }
> = {
  "privacy-policy": {
    title: "Privacy Policy",
    eyebrow: "Legal",
    intro: "This page will contain the RULINGMIND Academy Privacy Policy.",
    pendingTitle: "Privacy Policy in preparation",
    pendingText: "The Privacy Policy is being prepared. It will be published here after management and legal approval.",
    related: {
      heading: "Related pages",
      links: [
        { label: "Contact", text: "The contact form can be used for messages and privacy requests once online submissions open.", href: "/contact", order: 1, published: true },
        { label: "Terms", text: "Placeholder until approved.", href: "/terms", order: 2, published: true },
        { label: "FAQ", text: "Answers based on confirmed information.", href: "/faq", order: 3, published: true },
      ],
    },
    /**
     * Batch 2D DRAFT for the Enquiry and Contact forms. Not approved, not a
     * legal policy and no compliance is claimed. Online submissions stay
     * disabled until this notice is approved.
     */
    draftNotice: {
      id: "form-privacy",
      badge: "Draft – awaiting approval",
      heading: "Draft privacy notice for the enquiry and contact forms",
      intro:
        "This draft explains how the enquiry and contact forms on this website would handle personal information. It has not been approved yet, and the forms do not accept submissions until it is.",
      version: "draft-2026-12",
      versionLabel: "Notice version",
      awaitingLabel: "Awaiting approval",
      sections: [
        {
          id: "collected",
          heading: "What is collected",
          paragraphs: ["Only the details typed into the form:"],
          items: [
            "Enquiry form: parent or guardian name, mobile number, email address (optional), student name (optional), class, programme (worked out from the class), board, subject and an optional message.",
            "Contact form: name, whether you are a parent or guardian, an adult student or other, email address, mobile number (optional), subject and message.",
            "The date and time of the submission and the version of this notice you agreed to.",
          ],
          order: 1,
          published: true,
        },
        {
          id: "not-collected",
          heading: "What is not collected",
          items: [
            "No Aadhaar numbers, passwords, payment details or school records. Please do not include them in a message.",
            "Students under 18 are not asked for their own contact details; a parent or guardian is the contact.",
            "The forms set no cookies and use no analytics or third-party form services.",
          ],
          order: 2,
          published: true,
        },
        {
          id: "why",
          heading: "Why it is collected",
          paragraphs: [
            "To reply to your enquiry or message. The details are not used for advertising and are not sold.",
          ],
          order: 3,
          published: true,
        },
        {
          id: "storage",
          heading: "How it is stored",
          paragraphs: [
            "Submissions are sent over the website's own connection to the Academy's own server and stored in the Academy's database. They are not sent by email or to any outside service. Each submission gets a reference number.",
          ],
          order: 4,
          published: true,
        },
        {
          id: "access",
          heading: "Who can access it",
          paragraphs: [
            "Only authorised Academy staff who reply to enquiries and messages. The exact roles that will have access are awaiting approval.",
          ],
          status: "awaiting",
          order: 5,
          published: true,
        },
        {
          id: "retention",
          heading: "How long it is kept",
          paragraphs: [
            "The retention period is awaiting approval and will be stated here before the forms are switched on.",
          ],
          status: "awaiting",
          order: 6,
          published: true,
        },
        {
          id: "rights",
          heading: "Correction and deletion",
          paragraphs: [
            "You can ask for your details to be corrected or deleted. Quote your reference number if you have one. Use the contact form and choose “Privacy request”, or the official privacy contact once it is published.",
          ],
          order: 7,
          published: true,
        },
        {
          id: "privacy-contact",
          heading: "Privacy contact",
          paragraphs: ["The official contact for privacy requests will be published here after approval."],
          status: "awaiting",
          order: 8,
          published: true,
        },
      ],
    },
  },
  terms: {
    title: "Terms",
    eyebrow: "Legal",
    intro: "This page will contain the RULINGMIND Academy Terms.",
    pendingTitle: "Terms in preparation",
    pendingText: "The Terms are being prepared. They will be published here after management and legal approval.",
    related: {
      heading: "In the meantime",
      links: [
        {
          label: "Privacy notice (draft)",
          text: "How the forms would handle personal information.",
          href: "/privacy-policy#form-privacy",
          order: 1,
          published: true,
        },
        {
          label: "Admissions",
          text: "What is confirmed and what is awaiting approval.",
          href: "/admissions",
          order: 2,
          published: true,
        },
        { label: "Contact", text: "How to reach the Academy.", href: "/contact", order: 3, published: true },
      ],
    },
  },
};

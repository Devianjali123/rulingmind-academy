# Phase 2D: dry run for the four form-page drafts (NOT applied)

Prepared 2026-12-24, read-only. **Nothing was changed in the development database, no draft was edited, nothing was
published.** Applying this needs the owner's separate approval, a fresh verified MySQL and media backup, and a
tool run like the Stage 4A-4 one (dry run, then apply with the reviewed fingerprint).

## Why the four pages differ

All four website pages use one template (`frontend/src/components/site/FormPage.tsx`): a banner (`CmsPageHero`, with
the breadcrumb and the main heading), the form section (eyebrow, heading, the form, and the side panel “Before you
start”), and the closing band (`CmsCtaBand`, “Prefer to read first?”). The wording is in
`frontend/src/content/pages/forms.ts`; the side panel and the band reuse the wording of `/enquiry`
(`frontend/src/content/pages/enquiry.ts`), without the point “For parents and guardians”, which belongs to the Parent
Enquiry only.

The CMS drafts were made in Stage 4A-4 (`backend/apps/cms/form_pages.py`, `new_document`) with **one section only**:
the form, with an empty eyebrow and an empty side panel (`asideHeading` "", `points` [], `asideLink` none). The
breadcrumb (Home › page title) is already in each draft, but the website draws it inside the banner, so it is not
shown without one. No banner and no closing band exist in the drafts; hence no main heading.

## What would change, for every page

- **Added before the form:** a `hero` section (layout “artwork”, as on `/enquiry`), wording status *draft*.
- **The existing form section:** only four fields are filled; every other field of the form (field text, choices,
  messages, privacy link, success text, settings) stays exactly as it is.
- **Added after the form:** a `cta_band` section, an exact copy of the one on `/enquiry` (wording status *draft*).
- SEO title and description, the breadcrumb, page path and kind: unchanged. No image is uploaded: the banner uses a
  built-in illustration already allowed by the CMS (`apps/cms/fields.py`, `ILLUSTRATIONS`); the side-panel icons
  (`book`, `clipboard`, `shield`) are the ones `/enquiry` already uses. **No missing images or assets.**
- History: the change would be saved as a new version of each draft, like every edit (the earlier versions stay and
  can be restored; the audit log records the field names only). The pages stay unpublished; publishing still needs
  the two-person process.
- Every wording below already exists on the present website; nothing new is written. No consent, guardian or
  privacy wording is added (the empty `minorNote` of these forms stays empty, awaiting the owner).

## `/enquiry/student` (Student enquiry)

Section order after the change: **1. banner (new) → 2. form (existing) → 3. closing band (new).**

**1. Banner (`hero`, new)**

- Eyebrow: “Enquiry”
- Main heading (h1): “Send a student enquiry”
- Introduction: “Ask about any class from 6 to 12. The form asks for the contact details of a parent or guardian, not the student's own.”
- Highlights: “Classes 6–12”; “Parent or guardian contact”; “No place reserved”
- Buttons: “Go to the form” → `#student-enquiry-form`; “See the programmes” → `/programmes`
- Illustration: `admissions` (decorative, empty alt text, as on the website); pattern `waves`

**2. Form section (existing; four fields filled, nothing else changes)**

- Heading stays “Student enquiry”.
- Eyebrow: empty → “Enquiry”
- Side-panel heading: empty → “Before you start”
- Side-panel points: none →
  - “Every class, 6 to 12”: “Choose the student's class; the programme is set automatically.” (icon `book`)
  - “No place is reserved”: “An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.” (icon `clipboard`)
  - “Only what is needed”: “Do not include Aadhaar numbers, passwords, payment details or school records.” (icon `shield`)
- Side-panel link: none → “Read the privacy notice (draft)” → `/privacy-policy#form-privacy`

**3. Closing band (`cta_band`, new; the same as on `/enquiry`)**

- Eyebrow “Explore. Achieve. Lead.”; heading “Prefer to read first?”; text “See what is confirmed for admissions, or read the frequently asked questions.”
- Links: “Admissions” → `/admissions`; “FAQ” → `/faq`; “Contact” → `/contact`
- Learning portal line: “Already a student? Continue to the learning portal.” (Student Login: https://learn.rulingmind.com)

<details><summary>Exact section data for this page (the other three follow the same shape)</summary>

```json
{
 "new_hero": {
  "id": "hero",
  "type": "hero",
  "visible": true,
  "wording": "draft",
  "settings": {
   "layout": "artwork"
  },
  "content": {
   "eyebrow": "Enquiry",
   "title": "Send a student enquiry",
   "intro": "Ask about any class from 6 to 12. The form asks for the contact details of a parent or guardian, not the student's own.",
   "image": {
    "illustration": "admissions",
    "alt": ""
   },
   "pattern": "waves",
   "highlights": [
    {
     "id": "classes-6-12",
     "visible": true,
     "text": "Classes 6–12"
    },
    {
     "id": "parent-or-guardian-contact",
     "visible": true,
     "text": "Parent or guardian contact"
    },
    {
     "id": "no-place-reserved",
     "visible": true,
     "text": "No place reserved"
    }
   ],
   "links": [
    {
     "id": "go-to-the-form",
     "visible": true,
     "label": "Go to the form",
     "href": "#student-enquiry-form"
    },
    {
     "id": "see-the-programmes",
     "visible": true,
     "label": "See the programmes",
     "href": "/programmes"
    }
   ]
  }
 },
 "form_fields": {
  "eyebrow": "Enquiry",
  "asideHeading": "Before you start",
  "points": [
   {
    "icon": "book",
    "title": "Every class, 6 to 12",
    "text": "Choose the student's class; the programme is set automatically.",
    "id": "every-class-6-to-12",
    "visible": true
   },
   {
    "icon": "clipboard",
    "title": "No place is reserved",
    "text": "An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.",
    "id": "no-place-is-reserved",
    "visible": true
   },
   {
    "icon": "shield",
    "title": "Only what is needed",
    "text": "Do not include Aadhaar numbers, passwords, payment details or school records.",
    "id": "only-what-is-needed",
    "visible": true
   }
  ],
  "asideLink": {
   "label": "Read the privacy notice (draft)",
   "href": "/privacy-policy#form-privacy"
  }
 },
 "new_cta": {
  "id": "cta",
  "type": "cta_band",
  "visible": true,
  "wording": "draft",
  "settings": {
   "layout": "band"
  },
  "content": {
   "eyebrow": "Explore. Achieve. Lead.",
   "heading": "Prefer to read first?",
   "text": "See what is confirmed for admissions, or read the frequently asked questions.",
   "links": [
    {
     "id": "admissions",
     "visible": true,
     "label": "Admissions",
     "href": "/admissions"
    },
    {
     "id": "faq",
     "visible": true,
     "label": "FAQ",
     "href": "/faq"
    },
    {
     "id": "contact",
     "visible": true,
     "label": "Contact",
     "href": "/contact"
    }
   ],
   "showPortal": true,
   "portalText": "Already a student? Continue to the learning portal."
  }
 }
}
```

</details>

## `/enquiry/course` (Course enquiry)

Section order after the change: **1. banner (new) → 2. form (existing) → 3. closing band (new).**

**1. Banner (`hero`, new)**

- Eyebrow: “Enquiry”
- Main heading (h1): “Ask about a course”
- Introduction: “If you are not sure which course, choose “Not sure yet”.”
- Highlights: “Classes 6–12”; “No place reserved”
- Buttons: “Go to the form” → `#course-enquiry-form`; “See the programmes” → `/programmes`
- Illustration: `programmes` (decorative, empty alt text, as on the website); pattern `waves`

**2. Form section (existing; four fields filled, nothing else changes)**

- Heading stays “Course enquiry”.
- Eyebrow: empty → “Enquiry”
- Side-panel heading: empty → “Before you start”
- Side-panel points: none →
  - “Every class, 6 to 12”: “Choose the student's class; the programme is set automatically.” (icon `book`)
  - “No place is reserved”: “An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.” (icon `clipboard`)
  - “Only what is needed”: “Do not include Aadhaar numbers, passwords, payment details or school records.” (icon `shield`)
- Side-panel link: none → “Read the privacy notice (draft)” → `/privacy-policy#form-privacy`

**3. Closing band (`cta_band`, new; the same as on `/enquiry`)**

- Eyebrow “Explore. Achieve. Lead.”; heading “Prefer to read first?”; text “See what is confirmed for admissions, or read the frequently asked questions.”
- Links: “Admissions” → `/admissions`; “FAQ” → `/faq`; “Contact” → `/contact`
- Learning portal line: “Already a student? Continue to the learning portal.” (Student Login: https://learn.rulingmind.com)

## `/enquiry/class` (Class enquiry)

Section order after the change: **1. banner (new) → 2. form (existing) → 3. closing band (new).**

**1. Banner (`hero`, new)**

- Eyebrow: “Enquiry”
- Main heading (h1): “Ask about a class”
- Introduction: “Any class from 6 to 12: Foundation, Excel and Aspire.”
- Highlights: “Classes 6–12”; “No place reserved”
- Buttons: “Go to the form” → `#class-enquiry-form`; “See the programmes” → `/programmes`
- Illustration: `teaching` (decorative, empty alt text, as on the website); pattern `waves`

**2. Form section (existing; four fields filled, nothing else changes)**

- Heading stays “Class enquiry”.
- Eyebrow: empty → “Enquiry”
- Side-panel heading: empty → “Before you start”
- Side-panel points: none →
  - “Every class, 6 to 12”: “Choose the student's class; the programme is set automatically.” (icon `book`)
  - “No place is reserved”: “An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.” (icon `clipboard`)
  - “Only what is needed”: “Do not include Aadhaar numbers, passwords, payment details or school records.” (icon `shield`)
- Side-panel link: none → “Read the privacy notice (draft)” → `/privacy-policy#form-privacy`

**3. Closing band (`cta_band`, new; the same as on `/enquiry`)**

- Eyebrow “Explore. Achieve. Lead.”; heading “Prefer to read first?”; text “See what is confirmed for admissions, or read the frequently asked questions.”
- Links: “Admissions” → `/admissions`; “FAQ” → `/faq`; “Contact” → `/contact`
- Learning portal line: “Already a student? Continue to the learning portal.” (Student Login: https://learn.rulingmind.com)

## `/callback-request` (Callback request)

Section order after the change: **1. banner (new) → 2. form (existing) → 3. closing band (new).**

**1. Banner (`hero`, new)**

- Eyebrow: “Contact”
- Main heading (h1): “Callback request”
- Introduction: “Leave a name, a mobile number and the time of day you prefer for a call.”
- Highlights: “Classes 6–12”; “No place reserved”
- Buttons: “Go to the form” → `#callback-request-form`; “See the programmes” → `/programmes`
- Illustration: `contact` (decorative, empty alt text, as on the website); pattern `waves`

**2. Form section (existing; four fields filled, nothing else changes)**

- Heading stays “Request a callback”.
- Eyebrow: empty → “Contact”
- Side-panel heading: empty → “Before you start”
- Side-panel points: none →
  - “Every class, 6 to 12”: “Choose the student's class; the programme is set automatically.” (icon `book`)
  - “No place is reserved”: “An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.” (icon `clipboard`)
  - “Only what is needed”: “Do not include Aadhaar numbers, passwords, payment details or school records.” (icon `shield`)
- Side-panel link: none → “Read the privacy notice (draft)” → `/privacy-policy#form-privacy`

**3. Closing band (`cta_band`, new; the same as on `/enquiry`)**

- Eyebrow “Explore. Achieve. Lead.”; heading “Prefer to read first?”; text “See what is confirmed for admissions, or read the frequently asked questions.”
- Links: “Admissions” → `/admissions`; “FAQ” → `/faq`; “Contact” → `/contact`
- Learning portal line: “Already a student? Continue to the learning portal.” (Student Login: https://learn.rulingmind.com)

## Checks made for this dry run

- Every banner text was checked by script to occur, word for word, in `frontend/src/content/pages/forms.ts`; the
  side panel and band were copied from the `/enquiry` CMS document in the content export (whose rendering matches the
  website exactly, see `phase-2d-comparison.md`).
- The sections use only section types and layouts the CMS already allows on form pages (`hero` “artwork”,
  `cta_band` “band”, as on `/enquiry` and `/contact`).
- Cross-check with the browser snapshots of 2026-12-24 (protected test database): every line of visible text that
  the website shows on these four pages and the CMS page does not (25–32 lines per page) is in this proposal, apart
  from the labels drawn inside the banner illustrations themselves (for example “Explore”, “Achieve”, “Lead” in
  `TeachingArtwork.tsx`, the class numbers in `ProgrammesArtwork.tsx`), which come with the illustration. Nothing
  is shown on the CMS pages that the website does not show.
- **Not yet checked:** the drafts as they are now in the development database (not opened). The apply tool would
  read them, refuse to run if their form section differs from what this dry run expects, and validate the result
  with the CMS rules before saving.

## Owner decisions

1. Approve adding these sections (a development-database change; needs a fresh verified backup and separate approval).
2. The banner and band wording is *draft*, as everywhere else; wording approval stays part of publishing.

# Phase 2D-4: CMS pages compared with the present website

Read-only comparison made on 2026-12-24 in the **protected test database**. The website content was imported there
exactly as in the development database (23 pages, the 4 form pages of Stage 4A-4, the Class Enquiry correction of
4A-6, the 5 site-wide areas of Stage 9), then put live **in the test database only**. Each page was drawn twice in
headless Edge at 1366 px: once by the present website (CMS switch off) and once from the CMS (switch on). Nothing
was published, approved, rewritten or deleted in the development database; it was not opened.

**Pages that are identical in every respect checked: 23 of 27.**

| Page | Title | Description | Main heading | Visible words | Headings and order | Images | Header and footer |
|---|---|---|---|---|---|---|---|
| `/` | same | same | same | identical | same | same | same |
| `/about` | same | same | same | identical | same | same | same |
| `/admissions` | same | same | same | identical | same | same | same |
| `/callback-request` | same | same | different | 74% alike | different | same | same |
| `/class-6` | same | same | same | identical | same | same | same |
| `/class-7` | same | same | same | identical | same | same | same |
| `/class-8` | same | same | same | identical | same | same | same |
| `/class-9` | same | same | same | identical | same | same | same |
| `/class-10` | same | same | same | identical | same | same | same |
| `/class-10/ap-ssc` | same | same | same | identical | same | same | same |
| `/class-10/cbse` | same | same | same | identical | same | same | same |
| `/class-10/telangana-ssc` | same | same | same | identical | same | same | same |
| `/class-11` | same | same | same | identical | same | same | same |
| `/class-12` | same | same | same | identical | same | same | same |
| `/contact` | same | same | same | identical | same | same | same |
| `/enquiry` | same | same | same | identical | same | same | same |
| `/enquiry/class` | same | same | different | 72% alike | different | same | same |
| `/enquiry/course` | same | same | different | 72% alike | different | same | same |
| `/enquiry/student` | same | same | different | 75% alike | different | same | same |
| `/faculty` | same | same | same | identical | same | same | same |
| `/faq` | same | same | same | identical | same | same | same |
| `/privacy-policy` | same | same | same | identical | same | same | same |
| `/programmes` | same | same | same | identical | same | same | same |
| `/subjects/mathematics` | same | same | same | identical | same | same | same |
| `/subjects/science` | same | same | same | identical | same | same | same |
| `/teaching-method` | same | same | same | identical | same | same | same |
| `/terms` | same | same | same | identical | same | same | same |

“Visible words” compares the text of the main area line by line. “Images” compares uploaded pictures (by alt text)
and the number of drawn illustrations. Layout at 390, 820 and 1366 px is reported by the browser run (no sideways
scrolling, one main heading, accessibility checks).

## Differences, page by page

### `/callback-request`

- **Main heading:** website ['Callback request'] · CMS []
- **Words on the website, not in the CMS page:** “Home”; “Callback request”; “CONTACT”; “Callback request”; “Leave a name, a mobile number and the time of day you prefer for a call.”; “Go to the form”; “See the programmes”; “Classes 6–12”; “No place reserved”; “CONTACT”; “Checking form availability…”; “Before you start” … and 14 more lines
- **Words in the CMS page, not on the website:** “Online submissions are not open yet”; “This form will be switched on after the privacy notice is approved. Nothing you type here is sent or stored.”
- **Headings (different):** only on the website: h1 “Callback request”, h2 “Before you start”, h2 “Prefer to read first?”; only in CMS: none
### `/enquiry/class`

- **Main heading:** website ['Ask about a class'] · CMS []
- **Words on the website, not in the CMS page:** “Home”; “ENQUIRY”; “Ask about a class”; “Any class from 6 to 12: Foundation, Excel and Aspire.”; “Go to the form”; “See the programmes”; “Classes 6–12”; “No place reserved”; “Explore”; “Achieve”; “3”; “Lead” … and 17 more lines
- **Headings (different):** only on the website: h1 “Ask about a class”, h2 “Before you start”, h2 “Prefer to read first?”; only in CMS: none
### `/enquiry/course`

- **Main heading:** website ['Ask about a course'] · CMS []
- **Words on the website, not in the CMS page:** “Home”; “ENQUIRY”; “Ask about a course”; “If you are not sure which course, choose “Not sure yet”.”; “Go to the form”; “See the programmes”; “Classes 6–12”; “No place reserved”; “6”; “7”; “8”; “9” … and 20 more lines
- **Headings (different):** only on the website: h1 “Ask about a course”, h2 “Before you start”, h2 “Prefer to read first?”; only in CMS: none
### `/enquiry/student`

- **Main heading:** website ['Send a student enquiry'] · CMS []
- **Words on the website, not in the CMS page:** “Home”; “ENQUIRY”; “Send a student enquiry”; “Ask about any class from 6 to 12. The form asks for the contact details of a parent or guardian, not the student's own.”; “Go to the form”; “See the programmes”; “Classes 6–12”; “Parent or guardian contact”; “No place reserved”; “10”; “ENQUIRY”; “Before you start” … and 15 more lines
- **Headings (different):** only on the website: h1 “Send a student enquiry”, h2 “Before you start”, h2 “Prefer to read first?”; only in CMS: none

## What the differences mean

- **23 pages are identical** in title, description, main heading, visible words, headings and their order, images,
  header and footer. Their accessibility results (axe) are also the same as the present website's.
- **The 4 form pages** (`/callback-request`, `/enquiry/class`, `/enquiry/course`, `/enquiry/student`): the form
  itself is identical and closed (“Online submissions are not open yet”; nothing is sent or stored). What is
  missing is the part of the page around the form: the breadcrumb, the top banner with the main heading and its
  two buttons, the short facts row, “Before you start” and “Prefer to read first?”. These exist only in the
  website code; the CMS drafts of these pages (Stage 4A-4) hold the form section only. Because of this the CMS
  pages also have no main heading (axe: `page-has-heading-one`). **Owner decision needed:** add these sections
  to the four drafts (a change to development database records, which needs separate approval), or accept them
  as they are before switching on.
- On `/callback-request` the present website was still showing “Checking form availability…” when it was drawn;
  the CMS page had already received the answer (“not open yet”). Both end the same way: the form is closed.

## Accessibility items that already exist on the present website (not caused by Phase 2D)

- `label-content-name-mismatch` on every page: the header logo link is named “RULINGMIND Academy: home” while
  its visible text is “R RULINGMIND Academy”. Same markup in both modes.
- `color-contrast` on `/`, `/admissions` and `/subjects/mathematics`: very faint decorative numbers on cards.
- `definition-list` and `dlitem` on `/` and `/about`: a list of terms whose markup axe does not accept.

These are recorded for Stage 10 together with the real screen-reader test (not performed in this phase).

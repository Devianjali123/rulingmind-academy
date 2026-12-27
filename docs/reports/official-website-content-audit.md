# RULINGMIND Academy: official website content audit

**Date:** 2026-12-28. **Type:** read-only review. No content was written, changed or published, and no setting was
changed. Forms and the public CMS stayed OFF.

**Who this is for:** the owner, and anyone approving the website's wording, facts or legal text.

---

## How to read this report

**Where the website's words come from today:**
- With the public CMS switch OFF, the public website shows the wording in the project's content files
  (`frontend/src/content/`, plus `frontend/src/lib/site.ts`).
- The CMS holds a draft copy of all 27 pages in the database:
  - **0 pages are published**;
  - **126 of the 128 page sections are marked "draft wording"**;
  - the only 2 sections with approved wording are the Class 10 boards and subjects sections of the homepage, and
    those sections are hidden on the live homepage.
- Both sources were reviewed.

**Website-wide rules that are already followed:**
- No fees, faculty, results, testimonials, accreditation, contact details or schedules appear as facts.
- Every missing item is shown as "To be published after approval" or "Awaiting approval".
- The site says clearly: "We are not a school."
- No exam-board affiliation is claimed.
- The whole site is hidden from search engines (`noindex, nofollow`).

**Approval terms used below:**
- **Existing:** wording that is on the site now.
- **Missing:** a fact or text the site does not have yet.
- **Needs approval:** wording that is on the site but marked as a draft.
- **Placeholder or possibly misleading:** wording that stands in for real content, or could be read the wrong way.
- **Recommended correction:** a suggestion only. Nothing was applied, and no new facts were written.

---

## 1. Homepage content and banners

**Existing:**
- **Banner:** "Explore. Achieve. Lead.", "Online academic support · Classes 6–12" and "Online academic support and
  coaching for students in Classes 6 to 12 in Andhra Pradesh and Telangana", with a class strip linking to each
  class page.
- **About:** "We are not a school", and the three values (Explore, Achieve, Lead).
- **Learning at RULINGMIND Academy:** online; Classes 6–12; Andhra Pradesh and Telangana.
- **Programmes:** Foundation, Excel and Aspire.
- **Teaching approach, How to get started, Information for parents, FAQ preview, closing band.**

**Missing:** none of the following is stated, and correctly so until approved:
- what the Academy actually provides (sessions, materials, support format);
- fees, schedules, faculty, results.

**Needs approval:** every visible homepage section is marked as draft wording:
- in the code: banner, About, Learning, Programmes, Approach, Getting started, Parents, FAQ, closing band;
- in the CMS: all homepage sections except the two hidden Class 10 sections.

**Placeholder or possibly misleading:**
- "Official contact details will be published on the Contact page after approval" (Getting started). This is an
  honest placeholder.
- The closing band's "Send an enquiry" button leads to a form that does not accept submissions while the forms are
  off.

**Recommended correction:**
- Approve or revise the homepage wording section by section.
- While the forms are off, consider wording such as "Enquiries will open soon" near enquiry buttons, so visitors are
  not surprised when the form doesn't send.

## 2. About RULINGMIND Academy (`/about`)

**Existing:**
- Online academic support and coaching for students in Andhra Pradesh and Telangana; "Not a school".
- The three values.
- "What the Academy offers": the three programmes and their classes.
- "Independence: an independent academic support provider" (the board disclaimer).

**Missing:**
- The Academy's background or story.
- Who runs it, and the team.
- Any registered or legal name of the organisation.

**Needs approval:** all sections (draft wording).

**Placeholder or possibly misleading:** "Our story and team: Information about the Academy's background and team will
be published here after approval." This is an honest placeholder.

**Recommended correction:**
- The owner supplies the approved background and team text, or decides to hide that section at launch.
- Confirm the legal or organisation name that should appear on the site.

## 3. Foundation programme (Classes 6–8)

**Existing:**
- "Foundation · Classes 6–8: Online academic support for Classes 6, 7 and 8."
- Class pages 6, 7 and 8, each showing:
  - programme;
  - online format;
  - Andhra Pradesh and Telangana;
  - batches, faculty and fees marked "To be published after approval".

**Missing:**
- Boards and subjects for Classes 6–8. Each page says "will be published after approval".
- Course content, batches, timings, fees.

**Needs approval:** the class-page wording (draft).

**Placeholder or possibly misleading:** none misleading. The pending items are clearly labelled.

**Recommended correction:** fill in the Academics B4 checklist for Classes 6–8 (boards, subjects, courses). The class
pages can then show confirmed subjects and boards.

## 4. Excel programme (Classes 9–10)

**Existing:**
- "Excel · Classes 9–10".
- Class pages 9 and 10.
- Class 10 extra pages:
  - three board pages: CBSE, Telangana SSC, AP SSC;
  - two subject pages: Mathematics, Science;
  - a board disclaimer.

**Missing:**
- Boards and subjects for Class 9.
- Syllabus coverage, timetables and fees for each Class 10 board. These are shown as "will be published here after
  approval".

**Needs approval:** all wording (draft).

**Placeholder or possibly misleading:**
- **The Class 10 subject pages say "Science is also available for all three boards" and "Mathematics is also
  available for all three boards".** This presents availability as a fact.
  - It matches earlier approved Batch 1 facts (Class 10, Mathematics and Science, three boards).
  - However, the Academic records in the Admin Console have **no** board or subject offerings entered yet (B4 is
    empty).
  - So the website and the official records don't yet agree.
- The navigation shows Mathematics and Science labelled "Class 10" only. That is correct, but it may suggest those
  subjects aren't offered in other classes. Their status for other classes is unknown.

**Recommended correction:**
- Reconfirm the Class 10 board and subject facts.
- Enter them in the Academic records (B4) so the website and the records match.
- Decide whether Class 9 has its own boards and subjects.

## 5. Aspire programme (Classes 11–12)

**Existing:**
- "Aspire · Classes 11–12: Online academic support for Classes 11 and 12."
- Class pages 11 and 12, with the same layout as other classes.

**Missing:**
- Streams, subjects and boards for Classes 11–12.
- Batches, fees.

**Needs approval:** wording (draft).

**Placeholder or possibly misleading:** none. The pending items are clearly labelled.

**Recommended correction:** the owner confirms which subjects and boards (and any streams) Classes 11–12 cover, via
the B4 checklist.

## 6. Class and subject information

**Existing:**
- Seven class pages (6–12), all presented equally.
- The programme lock: Classes 6–8 Foundation, 9–10 Excel, 11–12 Aspire. This is enforced in the Admin Console.
- Board names and full names:
  - CBSE: Central Board of Secondary Education;
  - Telangana SSC: Board of Secondary Education, Telangana;
  - AP SSC: Board of Secondary Education, Andhra Pradesh.

**Missing:**
- Subjects and boards for every class except Class 10.
- Courses, academic years, delivery modes, batches.
- All 9 detailed Academic records tables are empty.

**Needs approval:** class and subject page wording.

**Placeholder or possibly misleading:** "Every class from 6 to 12" and "All seven classes are available" are approved
positioning. Make sure the Academy really can take enquiries for every class.

**Recommended correction:**
- Complete the B4 checklist (`docs/reports/academics-b4-data-entry-checklist.md`).
- Take a fresh backup.
- Enter the facts in the Admin Console. A second approver account is needed for batches and fees.

## 7. Teaching methodology and learning approach (`/teaching-method`)

**Existing:**
- "Our teaching approach is guided by the Academy's three values: Explore, Achieve and Lead."
- Online format.
- Learning portal (Student Login).
- Classes 6–12.

**Missing:**
- The actual method: how sessions are run, class size, materials, assessments, progress reports, doubt-clearing.
- The page says: "Detailed information about our teaching method will be published here after approval."

**Needs approval:** all wording (draft).

**Placeholder or possibly misleading:** the page is titled "Teaching Method" but contains only values, not a method.
It is honest, but thin.

**Recommended correction:** the owner supplies an approved description of the method. Until then, consider renaming
the menu item to "Our approach", or keep the current clear placeholder.

## 8. Contact information (`/contact`)

**Existing:**
- A contact page with clearly labelled "Awaiting approval" boxes for phone, email, address and social media.
- A location panel showing an illustration labelled "Illustration only. Not a real location". No map service is
  loaded.
- The contact form, which is switched off.
- Links to the FAQ, Admissions and the learning portal.

**Missing:**
- Official phone number, email address, postal address, social media accounts.
- A privacy contact.
- Office hours.

**Needs approval:** all wording (draft). The official details themselves must come from the owner.

**Placeholder or possibly misleading:**
- **There is currently no way for a visitor to contact the Academy:**
  - no published contact details;
  - the forms are off.
  - A real visitor would be stuck.
- The location panel includes a "Get directions" label next to a placeholder illustration. It is labelled as not
  real, but it should not appear at launch without a real location.

**Recommended correction:**
- Before any public launch, the owner supplies at least one approved contact channel (for example an official email
  address).
- Decide whether a physical location is shown at all for an online academy. If not, hide the location section.

## 9. Fees and admission information (`/admissions`)

**Existing:**
- "What is confirmed so far": all classes 6–12; Class 10 subjects and boards; online format; the three programmes.
- Fees, schedules, eligibility and admission procedure are each marked "To be published after approval".
- Clear statements:
  - "There is no application form on this website";
  - "Sending an enquiry does not reserve a place or guarantee admission".

**Missing:**
- Fees, payment terms, refund policy.
- Batch dates and schedules.
- Eligibility.
- The admission procedure.

**Needs approval:** all wording (draft). The fee facts must be officially confirmed. In the system they also need a
second approver before they can be shown.

**Placeholder or possibly misleading:**
- **"Enquiries are open for every class from 6 to 12"** (Admissions banner). While the forms are switched off,
  enquiries cannot actually be sent, so this statement is currently not true for a visitor.

**Recommended correction:**
- Until the forms open, change this to something like "Enquiries will open soon", or keep the wording but open the
  forms first.
- The owner supplies the approved fee, schedule and procedure facts (B4, Part 6).
- If fees are published, a refund and cancellation policy will also be needed. That is part of the Terms.

## 10. Privacy Policy, Terms and consent wording

**Existing:**
- **Privacy Policy page:** "The Privacy Policy is being prepared. It will be published here after management and
  legal approval."
- **A clearly labelled draft privacy notice for the forms** ("Draft – awaiting approval", version `draft-2026-12`).
  It covers:
  - what is collected and what isn't;
  - why;
  - storage;
  - who can access it;
  - retention, correction and deletion;
  - the privacy contact.
  - The access roles, retention period and privacy contact are marked "awaiting approval".
- **Terms page:** "The Terms are being prepared…".
- **Enquiry page safety notes:**
  - "A parent or guardian is the contact for students under 18";
  - "Do not include Aadhaar numbers, passwords, payment details or school records".

**Missing:**
- The final Privacy Policy and the Terms.
- An approved guardian-consent arrangement. A tick-box alone is not treated as valid consent.
- The retention period.
- The privacy contact.
- The access roles named in the notice.

**Needs approval:** the whole draft privacy notice and every legal text. These need management and legal approval,
not just wording approval.

**Placeholder or possibly misleading:**
- **The draft privacy notice is out of date.** It describes only the **Enquiry form** and the **Contact form**. The
  site now has **six** forms:

  | Form | What it collects |
  |---|---|
  | Contact | name, role, email, mobile, topic, message |
  | Parent enquiry | parent name, mobile, email, student name, class, programme, board, subject, message |
  | Student enquiry | student name, class, programme, board, subject, message, guardian name, guardian mobile, guardian email |
  | Course enquiry | name, role, mobile, email, course, class, programme, message |
  | Class enquiry | name, role, mobile, email, class, programme, board, message |
  | Callback request | name, mobile, preferred call time, class, programme, topic |

  - The Form Field Manager can also add extra fields to a form.
  - The notice does not mention the four newer forms, the preferred call time, or extra fields.
- The Privacy Policy page's "Related pages" describes Terms as "Placeholder until approved". That is accurate, but
  visible to visitors.
- The notice says "The forms set no cookies". **This needs a technical re-check** before approval, so the
  statement is certain to be true.

**Recommended correction:**
- Have the draft privacy notice revised (by the owner or a legal adviser) to cover all six forms and any extra
  fields.
- Confirm the cookie statement.
- Set the retention period, access roles and privacy contact.
- Prepare and approve the Privacy Policy and the Terms (including refund terms if fees are charged).
- Approve a guardian-consent arrangement before the forms open.
- Do not publish these pages or open the forms until this is done.

## 11. Footer, navigation and social links

**Existing:**
- **Main menu:** Home, About, Programmes, Subjects (Mathematics, Science, both labelled "Class 10"), Classes (6–12),
  Teaching Method, Contact, and a "Student Login" button.
- **Footer:**
  - the description "online academic support and coaching. We are not a school";
  - columns Academy, Classes, and Subjects and boards;
  - legal links to the Privacy Policy and Terms;
  - "© 2026 RULINGMIND Academy".

**Missing:**
- Social media links. None exist, which is correct until accounts are approved.
- The four newer form pages (`/enquiry/student`, `/enquiry/course`, `/enquiry/class`, `/callback-request`) are not
  linked anywhere. This is deliberate (Phase 2D C4, deferred until the forms open).

**Needs approval:** the menu and footer labels, and the CMS copy of the header and footer.

**Placeholder or possibly misleading:**
- **Student Login** links to `https://learn.rulingmind.com`. The code itself notes "It may not be live yet". If that
  portal isn't live, the button leads to an error.
- The FAQ answer "Student Login opens the RULINGMIND Academy learning portal at learn.rulingmind.com" depends on the
  same thing.
- The footer's "Faculty" link leads to a page with no faculty yet. It is labelled as awaiting approval.

**Recommended correction:**
- Confirm that `learn.rulingmind.com` is live before launch, or hide the Student Login button until it is.
- Decide whether the Faculty page stays in the footer before profiles exist.
- Add social links only once official accounts are approved.

## 12. Images, logos and other branding

**Existing:**
- **Logo:** the header and footer use a **placeholder text wordmark** (a gold "R" square plus "RULINGMIND Academy").
  The code labels it "PLACEHOLDER … until the official RULINGMIND Academy logo is provided".
- **Browser tab icon:** `app/icon.svg` is also a **placeholder** ("PLACEHOLDER icon until the official … logo is
  provided").
- **Images:** the website's own drawn illustrations (artwork for About, Programmes, Mathematics, Science, Teaching,
  Admissions, Contact, FAQ, Faculty) and a map placeholder. No photographs of people, and no uploaded images are
  used.
- **Colours and typography:** navy and gold brand colours, used consistently.

**Missing:**
- The official logo, in versions for light and dark backgrounds.
- An official browser icon.
- A social sharing image: no Open Graph image file exists, so shared links show no picture.
- Any real photographs, if wanted.

**Needs approval:**
- The official logo files.
- Confirmation that the brand colours and tagline "Explore. Achieve. Lead." are final. The tagline is already
  recorded as approved.

**Placeholder or possibly misleading:**
- Some illustrations draw sample text, such as "sin²θ + cos²θ = 1", "π" and the numbers 6–12. This is decorative
  only.
- The Contact artwork map is labelled as not real.

**Recommended correction:**
- The owner supplies the official logo and icon files. The wordmark and icon can then be replaced in a separate,
  approved change.
- Decide on a sharing image.

---

## Summary: what must be supplied or approved before launch

| Priority | Item | Who |
|---|---|---|
| 1 | At least one official contact channel (§8) | Owner |
| 2 | Privacy Policy, Terms, a revised privacy notice covering all six forms, a guardian-consent arrangement, retention period, privacy contact (§10) | Owner with legal/management approval |
| 3 | Fix the statements that are currently untrue for visitors while the forms are off: "Enquiries are open…" (§9) and enquiry buttons (§1) | Owner decision (wording change or opening the forms) |
| 4 | Class facts: subjects and boards for each class, courses, years; and reconfirm the Class 10 board and subject facts so the website matches the Academic records (§3–§6) | Owner (B4 checklist) |
| 5 | Fees, schedules, eligibility, admission procedure, refund terms (§9) | Owner (official confirmation; second approver needed) |
| 6 | Official logo and icon; sharing image (§12) | Owner |
| 7 | Confirm `learn.rulingmind.com` is live (§11) | Owner |
| 8 | Teaching method description, Academy background and team, faculty profiles (§2, §7) | Owner (optional for launch; placeholders can stay or be hidden) |
| 9 | Approve the draft wording of all 27 pages (126 draft sections in the CMS) | Owner, Publisher or Super Admin |

**Nothing in this report was applied.** No content was invented, written or published. No code, file, database record
or setting was changed apart from creating this report. Forms and the public CMS stayed OFF.

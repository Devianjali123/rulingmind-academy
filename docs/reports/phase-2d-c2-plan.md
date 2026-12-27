# Phase 2D C2: CMS form wording on the public site. Inspection and dry-run plan (NOT implemented)

Prepared 2026-12-24. Inspection only: no code, CMS content or database record was changed; the development database
was not connected; no migration; nothing published; forms stay off. Every step below needs the owner's approval.

## 1. Files inspected

| Area | Files |
|---|---|
| Website wording (code) | `frontend/src/content/forms.ts` (`formCommon`, the six `FormCopy` objects) |
| Public form | `frontend/src/components/forms/PublicForm.tsx`, `FormStatus.tsx`, `choices.ts`, `definitions.ts`, `validation.ts` |
| CMS rendering | `frontend/src/components/cms/FormPreview.tsx` (`FormBody`, `ClosedForm`), `PageView.tsx` |
| Export | `tools/content-export/documents.mjs` (form wording, lines ~436–500), `backend/apps/cms/import_data/website-content.json` |
| CMS rules | `backend/apps/cms/form_wording.py` (`MESSAGES`, `FORM_TEXT`, `MANAGED_LISTS`), `backend/apps/cms/fields.py` (`Text` tokens), `backend/apps/cms/library.py` (form section) |
| Drafts | `backend/apps/cms/form_pages.py` (Stage 4A-4 drafts copy `/enquiry`'s `messages`), `form_corrections.py` (4A-6) |
| Public API | `backend/apps/cms/public.py` (sends the published form section; hidden list items removed) |
| Choices | `backend/apps/enquiries/choices.py` (managed lists come from **published** form pages) |
| Tests | `backend/apps/cms/tests/test_form_pages.py` (code wording = CMS drafts), `test_form_corrections.py`, `test_public_api.py` |

## 2. Root cause of the export defect

`formCommon.validation.message` in `forms.ts` is a function that chooses its wording from the number:

```ts
message: (min, max) => min > 0 ? `Write between ${min} and ${max} characters.` : `Use no more than ${max} characters.`
```

The export (`documents.mjs`, line 447) calls it with **text** placeholders to get a template:

```js
invalidMessageRange: common.validation.message("{min}", "{max}"),   // "{min}" > 0 is false
invalidMessageMax:   common.validation.message(0, "{max}"),
```

`"{min}" > 0` is false in JavaScript, so the "between" branch is never taken and the range message is exported as
“Use no more than {max} characters.”, identical to the max message. Stage 4A-4 then copied `/enquiry`'s `messages` into
the four new form drafts, so **all six drafts** carry it. The existing test that compares code and CMS wording does not
catch it because both sides come from the same export. The CMS accepts it because `invalidMessageRange` only *allows*
`{min}` and `{max}`; it does not *require* them.

**Who sees it:** nobody today (the public form uses the code wording, which is right). If CMS wording were shown, a
visitor who wrote too little on **General Contact** or **Class Enquiry** (message 10–2000 characters) would be told
“Use no more than 2000 characters.” The other four forms use only the max message (minimum 0).

**No other wording is affected:** `validation.message` is the only function in the form wording; every other text is a
plain string exported as it is, and the 4A-4/4A-5 tests confirm the six drafts equal the code wording field by field.

## 3. The six drafts and the affected field

| Form | Page | Message length | Field | Now (expected, from the export) | After |
|---|---|---|---|---|---|
| General Contact | `/contact` | 10–2000 | `messages.invalidMessageRange` | “Use no more than {max} characters.” | “Write between {min} and {max} characters.” |
| Parent Enquiry | `/enquiry` | 0–1000 | same | same | same |
| Student Enquiry | `/enquiry/student` | 0–1000 | same | same | same |
| Course Enquiry | `/enquiry/course` | 0–1000 | same | same | same |
| Class Enquiry | `/enquiry/class` | 10–2000 | same | same | same |
| Callback Request | `/callback-request` | 0–1000 | same | same | same |

Only that one field changes on each page. `invalidMessageMax` (“Use no more than {max} characters.”) is already right.
The new text is not new wording: it is the text the public website shows today (`forms.ts`). The “now” column is taken
from the export and the 4A-4 code; the development values are confirmed only by the owner-run dry run, which refuses
a page whose text is different.

## 4. Proposed code changes (minimum, in order)

**4.1 Website wording, one template (output identical).** In `forms.ts`, store the two messages as templates and let
`message()` fill them, so the export no longer has to guess:

```ts
validation: {
  …,
  messageRange: "Write between {min} and {max} characters.",
  messageMax: "Use no more than {max} characters.",
  message: (min: number, max: number) =>
    fill(min > 0 ? formCommon.validation.messageRange : formCommon.validation.messageMax, { min, max }),
}
```

(`fill` is a new three-line helper that replaces `{name}` placeholders; today the class notice does the same with
`.replace(...)` in `PublicForm.tsx`.)

**4.2 Export.** `documents.mjs`: `invalidMessageRange: common.validation.messageRange`,
`invalidMessageMax: common.validation.messageMax`. Regenerate `website-content.json` (changes: the range message in the
six forms, and the fingerprints). No other content changes, which the import tests check.

**4.3 CMS safety check.** `form_wording.py`: `needs_tokens=True` for `invalidMessageRange` (`{min}` and `{max}` both
required) and `invalidMessageMax` (`{max}` required), so the mistake cannot be saved again. Because the six drafts
fail this check until corrected, 4.3 and the draft correction (5) go in together.

**4.4 Draft correction command** `correct_form_messages` (new module `form_message_corrections.py`, same design as
C1): dry run by default; `--apply --fingerprint`; for each of the six pages it requires the old text exactly, refuses a
page that is missing, in review, already corrected or edited, saves one new draft version + one audit entry
(`changed_fields: ["sections.form"]`), never publishes, never touches the forms switch. The fingerprint covers each
page's version number, checksum and new content.

**4.5 The public form reads CMS wording (CMS mode only).**

- `frontend/src/lib/cms/formWording.ts` (new): `formWordingFromCms(content)` → `{ copy: FormCopy, common: FormText }`,
  a pure mapping:
  - `copy`: `intro`←`formIntro`, `minorNote`, `groups` (legend, description), `fields`←`fieldText`
    (label, help, placeholder), `options`←`options` (the wording of the fixed Class and “I am” choices, and the starting
    copies of the managed lists), `classNotice`, `noGuarantee`, `submit`←`submitLabel`,
    `success`←`successTitle/Text/Again`.
  - `common`: required/optional marks, error summary, “Sending…”, loading/closed/unavailable states, the eight error
    messages, the four field messages, `messageRange`/`messageMax`, privacy tick-box label, link label and address
    (`privacyLink`), privacy-required message, anti-spam label.
- `content/forms.ts` gets `codeWording(form)` returning the same shape from the code (used when the switch is off).
- `PublicForm` and the parts of `FormStatus` that use words today (`AvailabilityNotice`, `PrivacyLinkText`,
  `SubmitButton`, `SuccessPanel`, `Notice`) take `wording` as an input instead of importing `formCommon`/`forms`
  directly. **No words are written in the components any more**; there are exactly two sources: the code file (switch
  OFF) and the published CMS section (switch ON).
- `FormBody` (CMS mode): `page.live ? <PublicForm form={…} wording={formWordingFromCms(content)} />`. Recommended:
  `ClosedForm` (Admin Console preview) uses the same mapping, so the preview and the public page cannot differ.
- Unchanged: fields and their order, required fields, lengths and formats (`definitions.ts`), field names, the server
  checks and messages, the choice values; board, subject and course from the academic records; the three managed lists
  already come from the **published** CMS pages through `/api/forms/options/` (server, `enquiries/choices.py`).
- **Server:** no change. The public page API already sends the published form section with its wording; only
  published versions leave, and publishing already needs approved wording and a second person.
- If a published form section is incomplete (it cannot be, because the CMS refuses to save one, but an old version
  could be restored), the mapping refuses and the page shows the form as unavailable; there is no hard-coded fallback
  (W12).

## 5. Dry-run report: exact draft changes

For each of the six drafts, one change, nothing else on the page:

```
PAGE <path>   form <form>
  messages.invalidMessageRange
    now:   "Use no more than {max} characters."
    after: "Write between {min} and {max} characters."
  every other field unchanged: yes
```

Development database effect when applied: 6 `cms_page` drafts updated, +6 `cms_pagerevision`, +6 `audit_auditevent`
(expected 41 tables, 454 → 466 rows). The pages stay unpublished. A real dry-run output (from the test database, and
then the owner's read-only run on development) comes with the implementation step.

## 6. Technical corrections vs wording that needs the owner's approval

| Technical, no new wording (approval of the change only) | Wording, the owner's explicit approval (Claude writes none of it) |
|---|---|
| 4.1–4.3 code changes (website text identical) | Privacy tick-box: “I have read the privacy notice and agree that the Academy may use these details to reply.” |
| 4.4 restoring the range message in six drafts to the text the website already shows | Privacy link label “Read the privacy notice”, its address, and “Please confirm that you have read the privacy notice.” |
| 4.5 mapping and component inputs | Closed-form text “This form will be switched on after the privacy notice is approved. Nothing you type here is sent or stored.” |
| Tests | Under-18 notes: `/enquiry` and `/contact` have draft notes; the four newer forms have **empty** notes (left empty on purpose) |
| | The privacy notice itself (`/privacy-policy`, draft) and the side-panel link text “Read the privacy notice (draft)” |
| | Approval of every form section's wording before it is published (already required by the CMS) |

## 7. Owner decisions required

1. Adopt C2 as described (CMS wording in CMS mode; code wording stays the switch-OFF copy until launch).
2. Approve the technical correction of the range message in the six drafts (a development-database change).
3. Privacy wording (tick-box, link label, required message, closed-form text): approve, change or have it reviewed.
4. Under-18 notes for Student, Course, Class Enquiry and Callback Request: wording, or confirm they stay empty; and
   confirm the existing `/enquiry` and `/contact` notes.
5. Hidden items: the CMS lets an editor hide a form part or a fixed choice (for example one class). The public API
   removes hidden items, so a hidden Class choice would leave a class out (against “all Classes 6–12 equally”), and a
   hidden part could leave out a required field. Recommendation: the mapping ignores hiding for the form parts and for
   the Class and “I am” choices (always shown), or the CMS refuses to hide them. Owner to choose.
6. Whether the Admin Console preview uses the same mapping (recommended).
7. Testing the messages in a browser needs the forms ON **in the temporary test server with the test database only**
   (never the development or real site). Approve, or accept unit-level tests for the messages.

## 8. Tests

- **Backend:** export tests (`test_import`) after regenerating; new tests for `correct_form_messages` (dry run writes
  nothing, needs the fingerprint, refuses an edited, in-review, missing or already corrected page, changes only that
  field, never publishes); the stricter `{min}`/`{max}` rule (a range message without `{min}` is refused);
  `test_form_pages` wording comparisons; public API sends the published form wording and not a newer draft; then the
  full backend suite (about 2 hours).
- **Mapping:** a test that every CMS key reaches the form, every placeholder is filled, and the code copy maps to the
  same words (with Node's built-in test runner, no new package, or via the browser runs).
- **Switch ON (test database, temporary servers):** a published form page with changed synthetic wording shows it;
  an unpublished draft change does not; all six forms; range message on General Contact and Class Enquiry, max message
  on the others; privacy text and link from the CMS; closed, loading and unavailable states; managed lists; one h1;
  desktop/tablet/phone; keyboard and axe accessibility.
- **Switch OFF:** all 27 pages word for word as the baseline (including the forms' closed state); `npm run check`.
- **Production build** (both modes): only with the owner's permission.

## 9. Risks

- The two copies (code for OFF, CMS for ON) can drift once editors change CMS wording; that is intended, and the
  export comparison test then applies only at import time. Launch decision: when the switch goes on for good, the code
  copy is only the fallback for the OFF mode.
- Restoring an old page version with the wrong range message would be refused by 4.3 at save time, so it cannot be
  published.
- Larger props to a client component (the wording, a few KB); no effect measurable on these pages.

## 10. Backup

**Yes**: the draft correction (4.4) changes six development drafts, so it needs a fresh verified MySQL root backup
first (as for C1). No migration; media not touched. The code changes (4.1–4.3, 4.5) need no database backup.

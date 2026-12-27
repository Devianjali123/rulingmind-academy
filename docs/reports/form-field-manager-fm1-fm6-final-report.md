# Form Field Manager — final report, FM-1 to FM-6

Report written 2026-12-27.

**Status:**
- **FM-1:** accepted by the owner (Option B).
- **FM-2:** accepted by the owner, including migration `enquiries.0008`.
- **FM-3, FM-4, FM-5 and FM-6:** built and verified on 2026-12-27; **accepted by the owner** (acceptance recorded 2026-12-28).
- **The Form Field Manager (FM-1 to FM-6) is complete and accepted.**

**What stays off and untouched:**
- Public forms (`ACADEMY_FORMS_ENABLED`) and the public CMS (`ACADEMY_PUBLIC_CMS`) remained OFF throughout.
- Nothing was published, deployed or pushed.
- The owner's development servers on ports 3000 and 8000 were never stopped or changed.

---

## 1. What was approved

**Field types:** short text, email address, Indian mobile number, whole number, drop-down, long text.

**Limits:**
- At most 8 additional fields per form. Switched-off fields count toward the 8.
- Short text: up to 200 characters. Long text: up to 2,000.
- Numbers: 0–999,999. Drop-downs: 1–20 choices.
- **S-A:** switched-on additional text fields together allow at most 1,500 characters (counted by their longest allowed answer).
- The 8 KB request limit is unchanged.

**Locked once published:**
- A field's key, type and drop-down values cannot change.
- A published field cannot be removed. It can only be switched off, and a choice can only be hidden.

**Permissions (P-A):**
- Only a Super Admin changes field lists.
- A different Super Admin or a Publisher approves and publishes (two-person rule).
- Viewer is read only. Enquiry Manager has no access to field management.

**Privacy:**
- Publishing a new, re-enabled or newly required field needs an explicit privacy confirmation. The audit records the confirmation and the privacy-notice version.
- Blocked categories: date of birth, Aadhaar, PAN, passport, passwords, OTP, payment or bank details, health, religion, caste.
- The Student Enquiry form never asks for a student's phone, email or address.
- A verified privacy request may empty optional additional answers. It is applied by a different person, audited, and nothing is deleted automatically.

---

## 2. Stage by stage

### FM-1: field lists in the page document (accepted)

**What it does:**
- Each form section may hold an optional `fields` list, in `backend/apps/cms/form_fields.py`. When the list is empty it is left out of the document, so existing pages are unchanged.
- Core fields keep their code rules:
  - they can be reordered within their own form part;
  - only fields the server treats as optional can be switched off;
  - the class and programme are always shown.
- Additional fields have `x_` keys, one of the six fixed types, safe limits and no custom patterns.
- Blocked categories and the Student Enquiry contact rule are enforced.

**Permissions and publishing:**
- Only a Super Admin can save or restore a field change. A refusal is audited as `cms.form_fields_refused` ("Form field change refused: Super Admin only").
- Publishing a newly collected or newly required field returns `409 privacy_confirmation_required` unless `privacyConfirmed` is `true`.
- When confirmed, the audit entry records `privacy-notice-confirmed` and `privacy-notice:<version>`.

**Option B (approved):**
- The general page editor never receives the field list: `library.py` filters out the `formFields` kind.
- The frontend `editor.ts` and `FieldEditor.tsx` are unchanged.
- An earlier attempt to edit them was blocked by auto mode. It was not worked around; Option B made it unnecessary.

**Files:**
- `apps/cms/form_fields.py` (new)
- `apps/cms/form_wording.py`
- `apps/cms/sections.py`
- `apps/cms/release.py`
- `apps/cms/services.py`
- `apps/cms/views.py`
- `apps/cms/library.py`
- `apps/audit/actions.py`
- `apps/cms/tests/test_form_fields.py`
- `docs/architecture.md`

**Backup:** `rulingmind-academy-file-backups/pre-fm1-2026-12-27/` (10 files and `SHA256.txt`).

**Results:**
- Browser driver: 21 passed, 0 failed.
- axe accessibility: 1 passed, 0 failed.

### FM-2: the server stores answers (accepted)

**Migration `enquiries.0008_submission_extra_answers`:**
- Adds `Submission.extra_answers` (JSON; database default `'{}'`).
- Adds `Submission.field_set` (varchar 80; database default `''`, e.g. `p12-r4`).
- Reversing it is refused while any answers exist.

**`apps/enquiries/fields_runtime.py` (new):**
- It reads only the PUBLISHED field list: the first published form page holding the form, the same rule as the managed choice lists.
- It checks each switched-on additional field with the existing rules for its type.
- Each answer is stored with its label, type and required flag; drop-downs also store the choice label.
- The following are not stored: empty optional answers, switched-off fields, unknown fields and draft-only fields.
- A switched-off optional core field is stored empty, whatever is sent.
- Error messages never repeat the value.

**Serializers:**
- Extra-field errors are merged with core-field errors.
- A `CMS_FORM` mapping links the server's form names (such as `class_enquiry`) to the CMS names (such as `class-enquiry`).

**S-A:** the 1,500-character total for switched-on text fields is enforced in `form_fields.py`. The test helper's text fields default to a 100-character limit.

**Approved fixes during FM-2:**
- **Fix 1:** database defaults for the new columns.
- **Fix 2:** the `LATEST` migration pin in `test_staff_handling.py` was updated to `0008`.

**Backups:**
- **Files:** `pre-fm2-2026-12-27/` (6 files and `SHA256.txt`).
- **MySQL:** `rulingmind-academy-db-backups/pre-fm2-2026-12-27/rulingmind_academy_dev-pre-fm2-2026-12-27.sql`.
  - Size: 671,023 bytes. SHA-256: `83349314510ac3dc6dab4ed22e8639c535f97cd8b8ed40a047f9fe19cba4ca4b`.
  - Verified: 43 tables, 495 rows matching the snapshot, completion line present, no 0008 columns.
  - The certutil `.sha256` file is UTF-16.

**Migration applied to the development database** with the owner's explicit approval. Afterwards:
- 43 tables and 496 rows: the only new row is in `django_migrations`, 42 → 43.
- 27 pages, 0 published, 0 submissions.

**Results:**
- Full suite before the migration: 2,107 passed.
- Enquiry and Form Field Manager tests after the migration: 630 passed.
- `tests/test_extra_fields.py` (new, 42 tests) includes a check that the model and migration 0008 agree.

### FM-3: public forms use only published lists

**Server:**
- `fields_runtime.published_all()` reads the lists of all forms in one query.
- While the forms are on, `GET /api/forms/options/` also returns `fields`. For each form with a published list it gives:
  - `fieldSet`;
  - the `order` of the shown fields;
  - the switched-on additional fields, limited to `PUBLIC_KEYS` (field, type, group, label, help, placeholder, required, minLength, maxLength, min, max);
  - for drop-downs, only the choices that are shown.
- Never sent:
  - drafts, item ids, visibility flags, switched-off fields or hidden choices;
  - anything at all while the forms are off.

**Website:**
- `PublicForm.tsx` and the new `extraFields.tsx`:
  - follow the published order and leave out switched-off optional fields;
  - draw each additional field with its own label, help text and example;
  - use a fixed input per type: text, email keyboard, phone keyboard, numeric keypad, drop-down or long text;
  - check answers as the server does, and send them.
- Without a published list, and before the options arrive, the form is exactly as built in code.
- `readOptions` in `choices.ts` refuses a malformed `fields` part; the form then stays closed.

**Tests:** `apps/enquiries/tests/test_public_fields.py` (25 tests). They cover:
- the off switch, drafts never sent, and a newer draft not changing what is sent;
- order, keys and visible choices only;
- the first published page counting;
- all six forms with every allowed type;
- refused wrong answers, with no value repeated in errors;
- required fields, and switched-off fields not taken;
- the query budget.

### FM-4: the Admin field manager

**Server (`apps/cms/form_field_manager.py`):**
- `GET /api/admin/cms/forms/<form>/fields/` is readable by every CMS role.
- `PUT` replaces only the form's field list in the page **draft**, through the normal `services.save_draft`. So the Super Admin rule, every check, the conflict rule, version history and audit (`form-fields`) are those of any draft save.
- Nothing is published. Saving takes a page out of review, as any draft change does.

**Screen `/admin/forms/<form>/fields`** (`FormFieldsModule.tsx`, linked from Forms as "Manage fields" for a Super Admin and "View fields" for others). It offers:
- the order, using Up and Down buttons that name their field;
- show and hide for optional core fields;
- add, edit and remove for additional fields. Published fields are locked; they can be switched off but not removed.
- the 8-field count, including switched-off fields, and the 1,500-character total;
- the rules, and the changes since the published version;
- server errors on the field they belong to;
- Undo, and a warning before leaving with unsaved changes.

**Publishing:**
- When the server answers `privacy_confirmation_required`, the publish dialog (`PublishPanel.tsx`) lists the new information.
- Publish stays disabled until the confirmation box is ticked.

**Review screen:** `FormFieldsNotice.tsx` shows a change to the field list, which the section-by-section comparison leaves out.

**Tests:** `apps/cms/tests/test_form_field_manager.py` (19 tests).

### FM-5: additional answers on the enquiry detail

**Detail screen:**
- The enquiry detail shows `additionalAnswers` with the label, type and required flag saved with each answer.
- Answers appear in the order of the published version recorded in `field_set`. If that version is missing, they are sorted by key.
- `record.fieldSet` is also shown.
- Existing enquiry permissions are unchanged: Viewer, Editor and Publisher get 403.

**Emptying an answer:**
- A verified privacy request, applied by a different person, may **empty** an optional additional answer (`admin_privacy.emptiable_answers`).
- The label, type and required flag stay. The value (and a drop-down's choice label) goes, and the answer is marked `emptied`.
- Required answers never change, and answers are never rewritten.
- Only field names reach the history and the audit log. Nothing is emptied or deleted automatically.
- The correction form offers "Empty the answer to: …" tick boxes, and the detail then shows "Emptied at the person's request".

**Tests:** `apps/enquiries/tests/test_additional_answers_admin.py` (17 tests).

### FM-6: final checks

- Documentation was updated.
- The content export was updated using the PF8 procedure.
- The full test suite, Ruff, `npm run check`, a production build, browser and accessibility tests and query budgets all passed. Details below.

---

## 3. Files changed and added in FM-3 to FM-6

**Backend, changed:**
- `apps/enquiries/fields_runtime.py`
- `apps/enquiries/choices.py`
- `apps/enquiries/admin_api.py`
- `apps/enquiries/admin_privacy.py`
- `apps/cms/views.py`
- `apps/cms/urls.py`
- `apps/cms/form_fields.py` (description text only)
- `apps/cms/import_data/website-content.json` (content export, PF8 procedure)

**Backend, new:**
- `apps/cms/form_field_manager.py`
- `apps/enquiries/tests/test_public_fields.py`
- `apps/cms/tests/test_form_field_manager.py`
- `apps/enquiries/tests/test_additional_answers_admin.py`

**Frontend, changed:**
- `components/forms/PublicForm.tsx`
- `components/forms/choices.ts`
- `components/admin/modules/FormsModule.tsx`
- `components/admin/release/PublishPanel.tsx`
- `components/admin/release/PageReviewModule.tsx`
- `components/admin/enquiries/EnquiryDetailModule.tsx`
- `components/admin/enquiries/EnquiryActions.tsx`
- `lib/admin/enquiries.ts`

**Frontend, new:**
- `components/forms/extraFields.tsx`
- `components/admin/forms/FormFieldsModule.tsx`
- `components/admin/forms/FormFieldsNotice.tsx`
- `lib/admin/formFields.ts`
- `app/admin/(console)/forms/[form]/fields/page.tsx`

**Documentation:** `docs/architecture.md` (FM-3, FM-4 and FM-5 entries).

**Left alone:**
- No existing test was changed or weakened.
- The illustration-picker accessibility issue is still untouched.

---

## 4. Database and migrations

- No migration was needed after 0008.
- The development database is 43 tables, 496 rows, 27 pages and 0 published.
- Every table's row count and checksum is identical to the start of FM-3.
- No test database was left behind.

---

## 5. Backups (under `rulingmind-academy-file-backups`)

| Folder | Contents | SHA-256 of its `SHA256.txt` |
|---|---|---|
| `pre-fm3-2026-12-27` | 19 files and a README | `86125b81fc27f384e308f2340314b93ed59ebb41117f78a9dd900cc38d5f4557` |
| `pre-fm4-2026-12-27` | 2 files (`PageReviewModule.tsx`, `form_fields.py`) | `27fa751386441ee988d7d0048fe5669b3227ea33c21650d8f205db83d5add24a` |
| `pre-fm6-content-export-2026-12-27` | the old content export | `2b4d2afd6eae2c97e62c78a416fb203e7d5c470c487906eb51b387a3a5445398` |

All three passed their checksum check at the end of FM-6.

**Backup limitation, accepted by the owner on 2026-12-27:** two files in `pre-fm3` were edited moments before the backup was taken, so their pre-FM-3 content was rebuilt.

- **`backend/apps/enquiries/fields_runtime.py`: exact.** Its SHA-256, `5093ebed0b1b8298e7ac2e17f37be620628028020f797cdbd23a65e69e0d29ee`, equals the checksum recorded in the FM-2 report.
- **`backend/apps/enquiries/choices.py`: rebuilt by reversing the two edits.**
  - No Git history, project copy or editor history exists.
  - The rebuilt copy matches, character for character (6,924 characters), the complete printout of the file kept in the Claude Code log from 2026-12-21 18:52 UTC. With the same line endings, both have SHA-256 `f1e8881ded9ed82c…`.
  - The log shows no other change to the file between that printout and the FM-3 edits.
  - **The original line endings cannot be proven.** This backup is verified against the full historical text but is **not byte-for-byte verified**.
  - Backup SHA-256: `4b70f00666216c05…`. The backup and the current edited file were both kept unchanged.

**Content export (PF8 procedure):**
- Old export: `68d10fc1145d2e1927a4ae4ed2a415d4dd17a86a104a7c0a3b48928730913b93` (backed up).
- New export: `da60c62a0948ec6097eaa3023b97796f86eeb13ab02e6a4d14e85747723f4361`.
- Only the `sources` checksums changed: of `PublicForm.tsx` and `choices.ts`, plus the new `extraFields.tsx`. The old checksums equal the files backed up before FM-3.
- Pages, records, form sections and the rest of the export are identical.
- The import fingerprint is unchanged: `4151d75d5f93e7f1`.

---

## 6. Tests and checks

**Backend:**
- Full suite (final): **2,168 passed, 0 failed** (13 min 51 s).
- Ruff check and format: clean across all 261 backend files.

**Frontend:**
- **`npm run check`** (type check and lint): passed after FM-4 and again after FM-5.
  - Afterwards, `next-env.d.ts`, `tsconfig.tsbuildinfo` and `.next/types` were restored. The build file list check passed.

**Production build** (temporary, for the browser tests): succeeded. The normal build was then restored and verified:
- every file matches, and the cache is identical (38 files);
- BUILD_ID is `vM1uNcO4SjX8p99hv9Brh`;
- `.next/dev/types` still has 4 files;
- `next-env.d.ts` is `0f706298…`, and no `tsbuildinfo` is left.

**Browser and accessibility tests:**
- **Ports:** temporary only. 3010 for the site, 8010 for the test backend on the protected test database (removed afterwards), 9346 for headless Edge.
- **Result: browser 49 passed, 0 failed; axe 8 passed, 0 failed.**
- **Covered:**
  - building a field list on the screen;
  - the blocked-category error on the field, and Undo;
  - 320 px with no sideways scrolling;
  - the read-only screen for a Publisher;
  - the review notice;
  - publishing by a second person with the privacy tick box;
  - locked published fields;
  - Viewer and Enquiry Manager access;
  - the public form: order, switched-off field gone, shown choices only, numeric keypad, browser checks, sent with a reference, 320 px;
  - the enquiry detail answers;
  - emptying an answer through the correction form.
- **Script fixes:** the first two runs failed only because of bugs in the test script (a capital letter in the page title, a wrong field label, one check that returned a page element instead of true or false). The script was corrected, not the site.
- **Forms switched on for testing:** for these browser tests only, the forms were switched on inside the throwaway test server process, as the automated tests do with `override_settings`. No setting, file or environment variable of the project changed.

---

## 7. Permissions and the two-person rule (verified)

- **Who changes fields:** only a Super Admin. Publisher and Editor get 403 `form_fields_super_admin`, which is recorded in the audit log.
- **Viewer:** can read the field list; saving is refused.
- **Enquiry Manager:** no access.
- **Saving** goes through the normal draft save and never publishes.
- **Publishing:**
  - The Super Admin who made the changes is refused (`own_changes`).
  - A second person (a Publisher) published after confirming the privacy notice.
- **Published fields:** key, type and choice values are locked. Removing or changing the type is refused; switching off is allowed.

---

## 8. Privacy and security

- Visitors receive only published, switched-on fields and the choices that are shown. Drafts never reach them; nothing is sent while the forms are off.
- The server checks every answer again. Error messages never repeat the value.
- Optional additional answers can only be emptied, by a verified request applied by a different person. Required answers never change.
- The history and the audit log hold only field names, never values. Nothing is deleted automatically.
- The 8 KB request limit and the 1,500-character text total are unchanged.
- No raw IP address or its hash is stored. Accounts, passwords, database users and `.env` files were not touched.

---

## 9. Query budgets (measured 2026-12-27; PF8 method: worst case + 2)

| What is measured | Measured | Limit |
|---|---|---|
| Form choices request, forms on (none, one or six published lists) | 20 queries, no growth | 22 |
| Field manager read | 6 queries, no writes | 8 |
| Enquiry detail with additional answers (with a possible duplicate on file) | 13 without answers, 14 with (one more query) | 16 for this case |

The existing PF8 limits (including detail 13 and forms options 2 with the forms off) are unchanged and still pass.

---

## 10. Known limitations

- **Answer order:** MySQL keeps the keys of a JSON object in its own order, not the order they were sent in. The detail takes the order from the published version recorded with the enquiry; if that version is missing, it sorts by key. Published versions are always kept.
- **Search:** additional answers are not included in enquiry search.
- **Page preview:** the admin page preview still draws the forms as built in code, without additional fields.
- **Review screen:** field-list changes appear in a summary panel, not in the section-by-section comparison.
- **Hidden form parts:** a required additional field placed in a form part that is hidden would make the form impossible to send. The same was already true of core fields.
- **Telugu text:** a form filled to the maximum in Telugu (3 bytes per character) can exceed 8 KB and get the existing "too long" message.
- **Test coverage:** there are no automated frontend unit tests; the website side was checked by type check, lint and the browser run.
- **Still to do in Stage 10:** the real screen-reader test and the accessibility check outside the Next dev overlay.
- **Backup:** the `choices.py` backup limitation described in section 5.

---

## 11. What stayed off and untouched

- Public forms and the public CMS remained OFF.
- No page was published in the development database; publishing happened only in the temporary test database.
- Nothing was deployed or pushed to GitHub.
- The owner's servers on ports 3000 and 8000 were not stopped or changed. The process number on port 8000 changed only because Django restarts itself when code changes.
- No cache files were deleted. `.next/dev` and the R3 `.pyc` were kept.
- The MFA concurrency issue and the illustration-picker issue remain untouched.

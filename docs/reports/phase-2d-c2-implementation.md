# Phase 2D C2: implementation report (code built and tested; six drafts NOT yet corrected)

Built 2026-12-24 under the owner's C2 approval. **The development database was not changed**: the six draft
corrections wait for a verified backup, the development dry run and the owner's separate approval. No migration;
nothing published; forms stay off on the development and public websites (switched on only in the temporary test
server with the protected test database, as approved); no deployment, no push. No privacy, legal, consent or
under-18 wording was written or changed.

## 1. Files created or changed

| File | Change |
|---|---|
| `frontend/src/content/forms.ts` | `validation.message()` (a number-based function) replaced by two templates `messageRange` / `messageMax`; new types `FormText`, `FormWording`; helpers `fillText`, `messageProblem`, `codeWording(form)`; unused `draft` flag of `formCommon` removed. Every visible word unchanged. |
| `frontend/src/components/forms/PublicForm.tsx` | Optional `wording` input; without it the code wording (`codeWording`), as before. All words now come from that one object (no `formCommon` import). |
| `frontend/src/components/forms/FormStatus.tsx` | `AvailabilityNotice`, `PrivacyLinkText`, `SubmitButton` take their words as inputs. |
| `frontend/src/lib/cms/formWording.ts` (new) | `formWordingFromCms(content)` → `{ wording, missing }`: the one mapping from a form section to the form's words; parts, fields and fixed choices always all shown; reports any missing text. |
| `frontend/src/components/cms/FormPreview.tsx` | Admin preview (`ClosedForm`) and the public CMS form (`LiveForm`) both use the mapping; the public form is not shown if wording is missing. |
| `tools/content-export/documents.mjs` | Exports `messageRange` / `messageMax` as they are (the defect fix). |
| `backend/apps/cms/import_data/website-content.json` | Regenerated: exactly 6 content differences (`invalidMessageRange` of the six forms); every rendered page identical. |
| `backend/apps/cms/form_wording.py` | `invalidMessageRange` must contain `{min}` and `{max}`, `invalidMessageMax` `{max}`; `_check_complete`: every part, field wording and fixed choice present and shown, every needed text (privacy confirmation included) filled. |
| `backend/apps/cms/form_message_corrections.py` (new), `management/commands/correct_form_messages.py` (new) | The six-draft correction: dry run, fingerprint, refusals, no publishing. |
| `backend/apps/cms/tests/test_form_messages.py` (new) | 38 tests: rules and command. |
| `backend/apps/cms/tests/helpers.py` | `complete_form(form)`: a full form section from the export, for tests. |
| `backend/apps/cms/tests/test_schema.py`, `test_library_corrections.py` | Four tests now start from a complete form section (they checked other rules with incomplete ones); one expectation changed: an empty success text is now refused. |
| `docs/architecture.md` | §4.12h item 8 and the form section note. |

## 2. Export correction

Root cause (unchanged from the plan): the export passed the text `"{min}"` to a function that chose its wording by
`min > 0`, which text never satisfies. Now the two messages are templates and the export copies them. Result
(old export kept at `…/scratchpad/stage2d/website-content.before-c2.json`): **6 differences, all
`invalidMessageRange`** (`/contact`, `/enquiry`, and the four newer forms): “Use no more than {max} characters.” →
“Write between {min} and {max} characters.”; records, other pages, newForms otherwise and every rendered page
identical; three website source files changed fingerprints.

## 3. CMS wording mapping

One function for both uses. Words from the section: intro, under-18 note, part titles and descriptions, field
labels/help/examples, fixed-choice wording, managed-list starting copies, class notice, no-guarantee line, submit,
success texts, required/optional marks, error summary, sending text, loading/closed/unavailable texts, eight error
messages, field messages, the two length templates, privacy tick-box text, link text and address, privacy-required
message, anti-spam label. From code only: which fields and parts exist and their order, required fields, lengths,
formats, choice values. Switch OFF: the code wording; nothing changes for visitors.

## 4. Required parts and fixed choices

- Server (`_check_complete`): a draft is refused if a part, a field's wording, a Class 6–12 choice or an “I am”
  choice is missing or hidden, or if the privacy tick-box text, its link, its message, or another needed text is
  empty. Managed lists stay editable and hideable (at least one shown; the privacy topic stays shown).
- Editor: already offers no Hide/Add/Delete/Move for those lists.
- Public mapping: ignores hiding for parts, fields and fixed choices; refuses to show a form with missing wording.
- The privacy confirmation field itself is in code and always shown.

## 5. Test results (all on the protected test database / temporary servers)

| Test | Result |
|---|---|
| TypeScript + ESLint (`npm run check`) | exit 0, no errors or warnings |
| Ruff check + format (`apps/cms`) | clean |
| New C2 tests `test_form_messages.py` (rules 29, command 9) | 38 passed |
| C1 tests, form pages, 4A-6 corrections, export (`test_import`) | passed (within the full suite) |
| Schema and library tests | passed |
| Browser C2 forms, switch ON (6 forms; CMS wording; synthetic published + draft-only wording; length, name, privacy messages; keyboard; 390/820 px; one synthetic submission; Admin preview ×2) | **96 passed, 0 failed** |
| Browser C2 forms, switch OFF | **88 passed, 0 failed** |
| Browser 27 pages, switch OFF (compared with the baseline) | **303 passed, 0 failed** |
| Browser 27 pages, switch ON | **230 passed, 0 failed** (was 226/4: the four missing h1 are fixed by C1) |
| Admin Console regression 5-5 | 60 passed, 0 failed; accessibility 7/0 |
| Admin Console regression 5-6 | 52 passed, 0 failed; accessibility 4 passed, 1 finding (development overlay only, see 6); repeated twice with the same result |
| Full backend suite (protected test database) | **1847 passed, 0 failed** (53 min 33 s) |
| Production build | **NOT RUN** (needs the owner's permission) |

## 6. Accessibility (automated axe checks; no real screen-reader test)

- Forms with errors shown, both modes, six forms: only the existing header-logo finding
  (`label-content-name-mismatch`); nothing on the forms. Admin preview: no findings.
- 27 pages, switch ON: `page-has-heading-one` gone; remaining as before: label-content-name-mismatch 26,
  color-contrast 3, definition-list/dlitem 1 (`/about`). Switch OFF: the same set as the baseline.
- Suite 5-6: one `region` finding on the skip link (“Skip to main content”) in the page editor with a Testimonials
  section. It appeared in both reruns. A diagnostic run shows the cause. axe treats a skip link as allowed outside the page
  landmarks only if it comes before the page's first link. Here the first link axe found was the **Next.js development
  overlay's** “Go to related documentation” button. That button is inside the overlay's shadow DOM and appears for the
  dev-only “instant navigation” notice. So axe no longer recognised the skip link. The overlay exists only in
  `next dev`; a production site does not have it. The skip link, the root layout and the page editor are unchanged by C2.
  This is not counted as fixed. It is to be confirmed by the accessibility check outside the development overlay
  that is already planned for Stage 10.

## 7. Database

No development-database change. Expected when the six drafts are corrected: +6 `cms_pagerevision`, +6
`audit_auditevent` (41 tables, 454 → 466 rows), nothing else.

## 8. Outstanding owner decisions (not written by Claude)

- Privacy tick-box text, link text and “Please confirm…” message: unchanged draft wording, awaiting approval/review.
- The privacy notice itself (`/privacy-policy`, draft) and the closed-form text that refers to it.
- Under-18 notes: the four newer forms stay **empty** until legally reviewed; the `/enquiry` and `/contact` draft notes
  unchanged, awaiting approval.
- Approval of every form section's wording before publishing (the CMS already requires it).

## 9. Still to do (needs the owner)

1. The owner makes a fresh MySQL root backup (`pre-phase2d-c2-2026-12-24`).
2. Claude verifies the backup independently and records the table and row counts.
3. Claude runs `correct_form_messages` as a **dry run** on the development database and reports the fingerprint.
4. **Stop.** The six drafts are corrected only after the owner's separate approval.

# 0004 — CMS content model

| | |
|---|---|
| Status | **Accepted** (Phase 2A approved; amended by Phase 2B Stage 1, see below) |
| Date | 2026-12-19 |
| Related | [architecture.md §5](../architecture.md#5-integrated-admin-panel-admin), [0003](0003-admin-console-authentication.md), [database-backup.md](../database-backup.md) |

## Context

All 23 website pages must become manageable from the Admin Console. Every
section and card needs independent text, images, icons, buttons, links,
order and visibility, and each of Classes 6–12 needs its own editable content.
Editors must not need any programming knowledge. The current appearance and
approved wording must be preserved. There must be no invented content, and
missing content must never silently fall back to the old hardcoded content.
The owner approved decisions 1–23 for Phase 2A on 2026-12-19.

## Decision

- **Whole-page JSON documents** (decision 1). Each `cms.Page` holds one draft
  document: `seo`, `breadcrumbs` and an ordered list of `sections`. Each
  section has an `id`, `type`, `visible`, `wording` (approved or draft),
  `settings` and `content`. The website code owns the layout of each section
  type. Everything in `content` is data.
- **A section library, not free-form HTML.** There are 20 section types
  (`apps/cms/library.py`). Their fields are typed and describe themselves to
  the Admin Console. Validation is strict:
  - no HTML in any text;
  - safe formatting (bold, italic, links, lists) is stored as structured JSON,
    never as HTML (decision 7);
  - links may only be internal paths, `#anchors`, `https://`, a single
    `mailto:` address or `tel:` numbers;
  - limits of 30 sections per page, 24 cards per list and 200 KB per page.
- **Shared facts live in relational tables** (`apps.academics`): programmes,
  classes 6–12, boards, subjects, offerings, years, delivery modes, courses,
  batches and fees. Page sections refer to them by key. Publishing is refused
  while a reference is missing or inactive. This is the "no silent fallback"
  rule (requirement F). The tables start empty (decision 16).
- **One template for every class page, with separate content** (decision 2).
  Each class page is its own `Page` row, optionally linked to its
  `ClassLevel`.
- **Revisions are append-only.** Every save, submission, publication, restore
  and import creates a `PageRevision`. All published and imported revisions
  are kept, plus the newest 100 others per page (decision 18).
- **Optimistic locking.** Every change carries the `lockVersion` the editor
  started from. If someone else saved in between, the change is refused
  with 409. Edits are never merged or overwritten silently.
- **Workflow.** Editors save and submit. Publishers review, request changes
  and publish. Since 2026-12-21 a second person must approve: whoever changed,
  restored or submitted a page cannot publish it (this replaces decision 5,
  which allowed publishing one's own edits). Unpublishing stays a one-person
  action. Core pages
  (`is_system`) cannot be unpublished or deleted; their sections can be
  hidden (decision 4). Only a Super Admin can create custom pages (decision 3).
  Custom pages can never use a core page's address or a system path.
- **Fixed role permissions** (decision 15). Eight new permissions are granted
  by the reversible migration `cms.0002`, matching `apps/accounts/roles.py`.
- **Site settings** come from a fixed registry. A setting that was never saved
  has no value, and nothing is substituted for it. Only a Super Admin can
  change the Student Login address, and only to `https://learn.rulingmind.com`
  (decision 20), even if another role is later given the settings permission.
- **Forms** (decision 21). Only the wording (labels, help text, messages) is
  content. Fields, validation and security stay in code. Wording is accepted
  only for fields that exist in code.
- **Audit.** Each change records the page plus the names of changed parts
  (`seo`, `section:<id>`, setting keys, field names). It never records content.
- **Multi-server ready** (decision 22). All state is in MySQL. Publish and
  unpublish send signals after the database commit. Phase 2C will connect
  cache revalidation to these signals.

## Amendment: Phase 2B Stage 1 (2026-12-19)

Mapping the 23 real pages onto the library showed that some section types
could not represent them exactly. Corrected before any content is imported:

- **Files.** `library.py` holds the section types, `form_wording.py` the form
  names and messages, `wording.py` the wording-approval rule, and
  `sections.py` only the validation.
- **Layouts.** Each section type lists the existing website designs it can use
  (`settings.layout`). Purely decorative parts belong to the layout; text,
  content icons and images are content. `settings.joined` keeps a section in
  the same band as the one above it.
- **Forms.** Field, group, option and message names now match the real forms,
  and a test compares them with the real serializers.
- **Wording approval is separate from publishing.** Only a Super Admin or
  Publisher may mark wording as approved, or change wording and keep it
  approved. When an Editor changes a section, its wording returns to draft.
  The rule is decided by role in `apps/accounts/roles.py`, so it needs no
  permission row and no migration.
- **Privacy notice version.** A published legal notice must show the version
  the forms record (`ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]`).
- **Permission flags.** The admin session response carries read-only CMS flags
  so that screens can hide what a role cannot use. The server still checks
  every request itself.

## Amendment: Phase 2B Stage 2, import (2026-12-19)

- **Two steps.** A Node script describes the current pages as CMS documents
  and records what each real page shows when rendered. A Django command checks
  that file. Neither changes a website file.
- **Dry run by default.** It runs in a read-only MySQL transaction and also
  refuses any statement that is not a read.
- **A real import is locked.** It needs `--apply` and the fingerprint of the
  reviewed dry run, no reported problems, unchanged website files and empty
  CMS tables. It is all-or-nothing and creates unpublished drafts only.
- **Draft marks are kept.** Wording counts as approved only where the website
  files already say so.
- **Not included:** menus, site settings, offerings, fees, batches, academic
  years, courses and delivery modes.

## Amendment: Phase 2B Stage 8, publishing (2026-12-20)

- **Publishing requires approved wording.** Each visible section must be
  approved separately first. This replaces the idea of one "Approve and
  publish" button.
- **New pages** are empty or an independent copy of an existing page.
- **Deleting** is possible only for a custom page that was never published and
  is not linked, after typing its address.
- **Unpublishing** a linked custom page needs an explicit confirmation of
  exactly the links that were shown.
- **`lockVersion` is required** for every change of a page.

## Amendment: Phase 2B Stage 9, site-wide areas (2026-12-20)

- **One document per area** replaces the menu tables and the settings registry:
  header, footer, details, contact, search and legal each have a draft,
  review, publishing and history of their own.
- **Contact, branding and legal** are changed and published by a Super Admin
  only. Editors prepare header, footer and search drafts.
- **Official details** carry an explicit approval that ends when the words
  change. Without it they are never shown.
- **Links to unpublished pages** in an area need an explicit confirmation.
- **Custom pages may use the legal document layout.** The text must be approved
  wording from the owner.
- **The old tables** `Menu`, `MenuItem` and `SiteSetting` stay empty and unused.
  Removing them needs its own approval.

## Consequences

- The public website is unchanged in Phase 2A. Phase 2B imports the current
  pages as unpublished drafts and adds preview. Phase 2D switches the public routes, and only after
  an exact comparison with the current pages passes.
- Adding a new kind of section means adding a section type in code and its
  layout on the website. Editors cannot inject markup.
- Uploaded images (Phase 2B Stage 7) extend the `Image` field.
- Rollback: `migrate cms zero`, then `migrate academics zero`
  ([database-backup.md §5](../database-backup.md)). The rollback is rehearsed
  by `apps/cms/tests/test_migrations.py`.

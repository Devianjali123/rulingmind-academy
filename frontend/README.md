# RULINGMIND Academy: frontend

Next.js (App Router) + TypeScript + Tailwind CSS v4. Public website and, later,
the integrated admin panel at `/admin`. **Status:** foundation (Step 4),
homepage (Step 5, Batch 1) and Batch 2A: the 11-section homepage plus
`/class-10`, `/class-10/cbse`, `/class-10/telangana-ssc` and
`/class-10/ap-ssc`; Batch 2B: `/about`, `/programmes`,
`/subjects/mathematics`, `/subjects/science`, `/teaching-method`;
Batch 2C: `/admissions`, `/contact`, `/faq`, `/faculty`; `/privacy-policy`
and `/terms` are placeholders. All public wording lives in
`src/content/` (`home.ts`, `class10.ts`, `academics.ts`, `navigation.ts`,
`legal.ts`, and `pages/` for Batch 2B/2C, shaped by `types.ts` for the future
Admin CMS); unapproved wording is marked `draft: true`. Other URLs show the branded 404 page. Design rules:
[../docs/design-system.md](../docs/design-system.md).

## Commands (run inside `frontend/`)

| Command | Purpose |
|---|---|
| `npm install` | Install dependencies (once) |
| `npm run dev` | Development server at <http://localhost:3000> |
| `npm run typecheck` | Generate route types and run the TypeScript check |
| `npm run lint` | ESLint |
| `npm run check` | Type-check + lint |
| `npm run build` | Production build |
| `npm start` | Serve the production build (after `npm run build`) |

`/api/*` is forwarded to Django at `BACKEND_INTERNAL_URL`
(default `http://127.0.0.1:8000`). Start the Django server separately when a
page needs the API.

## Structure

```
src/
├── app/
│   ├── layout.tsx         root layout: fonts, metadata, motion-mode script, skip link
│   ├── globals.css        design tokens (@theme), utilities, motion, accessibility
│   ├── not-found.tsx      branded 404
│   ├── icon.svg           PLACEHOLDER icon until the official logo is provided
│   └── (site)/            public layout; page.tsx (/), about/, programmes/, class-10/
│                          (+ cbse/, telangana-ssc/, ap-ssc/), subjects/mathematics/,
│                          subjects/science/, teaching-method/, admissions/, contact/, faq/,
│                          faculty/, enquiry/ (+ student/, course/, class/), callback-request/,
│                          privacy-policy/, terms/,
│                          class-6/ … class-12/ (planned classes, shared PlannedClassPage)
├── components/
│   ├── ui/                Container, Section, Button, GlassCard, Eyebrow, SkipLink
│   ├── motion/            Reveal (shared IntersectionObserver), PauseOffscreen
│   ├── forms/             PublicForm (all six forms), definitions (their fields),
│   │                      choices (where drop-downs come from), fields (accessible controls),
│   │                      FormStatus (notices, success), useFormSubmission (API),
│   │                      validation (mirrors the Django checks; server decides)
│   ├── decor/             BackgroundOrbs, FloatingSymbols, PlaceholderVisual
│   ├── illustrations/     HeroArtwork, SubjectArt, BoardMotif, ClassTenArtwork,
│   │                      BoardHeroVisual, About/Programmes/Mathematics/Science/
│   │                      TeachingArtwork, Admissions/Contact/Faq/FacultyArtwork,
│   │                      registry, Icons (SVG, no stock photos or logos)
│   └── site/              header, footer, PageHero, Breadcrumbs, FaqList, CtaBand,
│       │                  BoardPage, CmsBlocks, SubjectCompanion, PendingContent,
│       │                  LegalPlaceholderPage (+ draft privacy notice), FooterLink,
│       │                  ClassSelector (Classes 6–12), PlannedClassPage
│       ├── cards/         BoardCard, SubjectCard, ProgrammeCard
│       └── home/          the 10 homepage sections after the hero
├── content/               all public wording (CMS-ready: order, published, draft);
│                          types.ts = content shapes; pages/ = Batch 2B–2D pages;
│                          forms.ts = form labels, options and messages;
│                          academics.ts = programmes and per-class status and page (6–12);
│                          classes.ts = class selector and planned-class wording
└── lib/                   cn, site facts, stagger, motion-mode script, reveal observer
```

## Motion rules

- CSS animations only; animate `transform` and `opacity`. No animation
  library is installed.
- `<html data-motion="full | lite | reduced">` is set before first paint by
  `src/lib/motion-mode.ts`:
  - `reduced`: `prefers-reduced-motion` is on (takes priority);
  - `lite` (lighter animations): 4 or fewer logical CPU cores, 2 GB or less
    memory, small screens (≤ 767px) or touch devices;
  - `full`: everything else.
- Content is never hidden without JavaScript; a CSS fail-safe reveals it after
  2.5 s if the reveal script does not run.
- Redesign effects (`globals.css` §10): hero title underline grows in once,
  slow light sweep on dark heroes and CTA bands (`.hero-sheen`), gold
  underline on text links (`.link-underline`), shine on primary buttons
  (`.btn-shine`), smooth FAQ open/close where `interpolate-size` is supported,
  hero background patterns (`grid`, `rings`, `dots`, `diagonal`, `waves`).
  Sweeps and loops stop in lite mode; sweeps, underline and shine are off
  with reduced motion.

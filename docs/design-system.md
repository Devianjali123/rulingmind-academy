# RULINGMIND Academy — Design System

*Explore. Achieve. Lead.*

Status: **Approved (Phase 1).** Decision record:
[0002 — Animated design system](decisions/0002-animated-design-system.md).

This document defines the visual and motion language for **every** RULINGMIND
Academy page. Pages are built only from the shared tokens and components
described here, so colour, timing, easing and effects stay consistent.

---

## 1. Design goals

- **Premium, modern 2026 EdTech brand**: not a basic template, ordinary
  coaching-centre website or static page.
- **Animation is a design requirement**, applied with restraint: smooth,
  elegant and professional, never childish or distracting.
- **Fast, readable, accessible and responsive** at all times. No animation may
  delay page loading or hide important content.

| Surface | Character |
|---|---|
| Public website | Rich: gradients, glassmorphism, scroll reveals, interactive cards, elegant transitions |
| Admin panel (`/admin`) | Same branding, **minimal animation**: fast and professional for daily work |

---

## 2. Technology

| Concern | Choice |
|---|---|
| Styling | **Tailwind CSS v4**: design tokens defined once as CSS variables (`@theme`) |
| Simple animation | **Plain CSS** (transitions, keyframes, scroll-driven animations) |
| Complex React animation | **Motion** (`motion` package, formerly Framer Motion), only where genuinely required |
| Scroll reveal | Small in-house `IntersectionObserver` helper (no library) |

**Rules**

1. Prefer CSS. Use Motion only when an effect needs React state, enter/exit of
   unmounting elements, or shared layout animation.
2. Motion is loaded with `LazyMotion` + `m` components (small initial bundle)
   and wrapped in `MotionConfig reducedMotion="user"`.
3. No other animation libraries (no GSAP, AOS, Lottie, particles, etc.).
4. Animate **`transform` and `opacity`** only, wherever possible.
5. Forbidden: heavy 3D, WebGL, autoplay video, continuous particle effects.

**Implementation status (Step 4, frontend foundation):** all animation is
**plain CSS**: transitions, keyframes (`fade-up`, `fade-in`, `float`,
`gradient-drift`) and the in-house `IntersectionObserver` reveal helper.
**No animation library is installed**: no Motion, GSAP, AOS, Lottie or
particle library. Motion will be added only if a later page genuinely needs
it (rule 1), and only with approval.

---

## 3. Colour tokens

| Token | Value | Use |
|---|---|---|
| `navy` (primary) | `#10264D` | Headers, navigation, primary surfaces, text on light backgrounds |
| `blue-deep` | `#163A74` *(proposed)* | Gradient partner |
| `blue-bright` | `#1E4FA3` *(proposed)* | Gradient partner, highlights on dark |
| `gold` (accent) | `#C49A42` | Accents, CTAs, dividers, icons |
| `gold-light` | `#E3C27A` *(proposed)* | Glows and accent lighting |
| `white` | `#FFFFFF` | Backgrounds, text on navy |

*Proposed* values may be fine-tuned during implementation; the three brand
colours (navy, gold, white) are fixed.

### Contrast rules (WCAG AA)

- Gold on navy ≈ **5.7:1**: allowed for text.
- White on navy: allowed for all text.
- Gold on white ≈ **2.6:1**: **fails** for text. Gold is never used for body
  text on white; only for accents, borders, icons, glows and large decorative
  elements.
- Text over gradients, glass or images must still meet AA against the darkest
  and lightest area behind it.

### Gradients

- **Primary:** navy → `blue-deep` → `blue-bright` (diagonal).
- **Gold accent lighting:** soft radial `gold-light` glow at low opacity on dark
  sections.
- **Background orbs:** 2–3 large, softly blurred navy/blue/gold circles behind
  content for depth.

---

## 4. Surface, depth and shape tokens

| Token | Purpose |
|---|---|
| Radius: `sm` 8px · `md` 14px · `lg` 20px · `xl` 28px · `full` | Rounded cards, buttons, images |
| Shadows: `soft`, `raised`, `floating` | Elegant layered navy-tinted shadows |
| Gold glow | Soft `gold-light` outer glow for important buttons (on its own layer) |
| Glass | Semi-transparent white/navy fill, 1px subtle border, `backdrop-filter: blur()` |
| Layers | Background gradient → orbs → content surfaces → glass cards → overlays |

**Glass fallback:** on low-power devices, when `backdrop-filter` is unsupported,
or with `prefers-reduced-transparency`, glass cards become solid
semi-opaque surfaces with the same border and radius.

---

## 5. Motion tokens

Used everywhere. No component defines its own timing.

| Token | Value | Typical use |
|---|---|---|
| `duration-quick` | 150 ms | Hover colour, focus ring |
| `duration-base` | 250 ms | Buttons, hover lift, menu items |
| `duration-smooth` | 450 ms | Accordions, cards, image zoom |
| `duration-entrance` | 700 ms | Section and hero entrances |
| `ease-premium` | `cubic-bezier(0.22, 1, 0.36, 1)` | Default for all motion |
| `ease-standard` | `cubic-bezier(0.4, 0, 0.2, 1)` | Colour / opacity only changes |
| `stagger` | 70 ms | Between items in a group |
| `stagger-max-items` | 6 | Items beyond this appear together |
| `distance-reveal` | 16–24 px | Entrance offset |
| `hover-lift` | −4 px | Card / button lift |
| `image-zoom` | scale 1.04 | Image zoom on hover |

No bounce, elastic or overshoot easing. No spinning or flashing effects.

---

## 6. Components and effects

### 6.1 Hero section

| Effect | Implementation |
|---|---|
| Staggered headline and paragraph | CSS keyframes (opacity + translateY), per-line delay via `--i` custom property. Starts when HTML arrives, not after JavaScript. Total ≤ 600 ms. |
| Animated gradient background | Oversized gradient layers moved by `transform` (not `background-position`, which repaints every frame). |
| Floating academic elements | 3–4 subtle SVG shapes (e.g. π, atom, compass, flask) drifting slowly with CSS keyframes; **paused when off-screen**; hidden on small screens and in lite mode. |
| Image reveal | Cover panel slides away (`transform`) while the image settles from scale 1.05 → 1. The hero image itself is **never** hidden or delayed. |
| Animated CTA buttons | Hover lift + gold glow layer fading in (opacity). Hover effects only on `(hover: hover)` devices. |

### 6.2 Scroll experience

| Effect | Implementation |
|---|---|
| Section reveal | `Reveal` component using `IntersectionObserver`; plays once. |
| Staggered programme / subject cards | `Stagger` group, 70 ms steps, max 6 items. |
| Image parallax | Native CSS scroll-driven animations (`animation-timeline: view()`) inside `@supports`; otherwise static. Disabled in lite mode. |
| Section transitions | Layered gradient edges, soft dividers and fade/translate entrances between sections. |

### 6.3 Interactive elements

| Element | Implementation | Library |
|---|---|---|
| Glass cards | Glass surface tokens + fallback | CSS |
| Hover lift and image zoom | `transform` + shadow on a pseudo-element (opacity) | CSS |
| Gold glow on key buttons | Glow pseudo-element, opacity transition | CSS |
| Navigation | Underline and sticky-header shrink in CSS. Mobile menu open/close and active-link indicator in **Motion** (`AnimatePresence`, `layoutId`) | CSS + Motion |
| FAQ accordion | Native `<details>/<summary>` (keyboard and screen-reader support built in), smooth height via `::details-content` / `interpolate-size` where supported, instant otherwise | CSS |
| Board switcher (CBSE / Telangana SSC / AP SSC) | Sliding indicator and content cross-fade | Motion |

### 6.4 Planned shared components

`AnimatedBackground`, `FloatingShapes`, `Reveal`, `Stagger`, `ParallaxImage`,
`ImageReveal`, `GlassCard`, `GlowButton`, `Accordion`, `SiteNav`,
`BoardSwitcher`, `SectionDivider`, `PlaceholderVisual`.

**Implemented in Step 4** (`frontend/src/components/`): `Container`,
`Section`, `Button` (its primary variant provides the gold glow planned as
`GlowButton`), `GlassCard`, `Eyebrow`, `SkipLink`, `Reveal`,
`BackgroundOrbs` (the planned `AnimatedBackground`), `PlaceholderVisual`.
The others are built with the pages that need them. The homepage (Step 5)
adds `FloatingSymbols` (the planned `FloatingShapes`), the `glass-nav`
header surface and the `gold-dark` text colour; other public pages are
pending.

---

## 7. Accessibility and performance safeguards

### 7.1 Content is never hidden

- All text is server-rendered in the HTML.
- The "hidden before reveal" state is applied **only** after the reveal script
  has loaded **and** motion is allowed. Without JavaScript, or if the script
  fails, all content is simply visible.
- The hero headline animation is short and CSS-driven so it does not delay
  Largest Contentful Paint.

### 7.2 Reduced motion

With `prefers-reduced-motion: reduce`:

- no translate, scale, parallax, floating or stagger;
- reveals become short opacity fades (or no animation);
- Motion follows the setting automatically (`reducedMotion="user"`).

### 7.3 Lite mode (mobile and low-powered devices)

**Requirement.** Lighter animations must be used on any of:

- small screens (`max-width: 767px`);
- touch-first devices (`pointer: coarse`);
- **4 or fewer logical CPU cores** (`navigator.hardwareConcurrency <= 4`);
- **2 GB or less memory** (`navigator.deviceMemory <= 2`).

The CPU and memory checks apply only where the browser reports them.
`prefers-reduced-motion: reduce` takes priority over lite mode (§7.2). The
mode is set on `<html data-motion="full | lite | reduced">` before first
paint.

**Implemented (Step 4)** in `frontend/src/lib/motion-mode.ts`:

| Condition | Mode |
|---|---|
| `prefers-reduced-motion: reduce` | `reduced` (takes priority over everything below) |
| Small screen (`max-width: 767px`) | `lite` |
| Touch-first device (`pointer: coarse`) | `lite` |
| 4 or fewer logical CPU cores (`hardwareConcurrency <= 4`) | `lite` |
| 2 GB or less memory (`deviceMemory <= 2`) | `lite` |
| Anything else | `full` |

In lite mode:

- no floating shapes and no parallax;
- fewer background orbs;
- solid surfaces instead of `backdrop-filter` blur;
- shorter staggers and distances.

### 7.4 Other accessibility rules

- Visible focus styles on every interactive element (gold focus ring on dark,
  navy on light).
- Full keyboard navigation, including the mobile menu and board switcher.
- Semantic HTML landmarks and headings; decorative visuals use
  `aria-hidden="true"`.
- Touch targets ≥ 44 × 44 px.
- Looping decorative animation pauses when off-screen.

### 7.5 Performance budget

| Metric | Target (mobile) |
|---|---|
| Lighthouse Performance | ≥ 90 |
| Lighthouse Accessibility | ≥ 90 |
| Largest Contentful Paint (LCP) | < 2.5 s |
| Cumulative Layout Shift (CLS) | < 0.1 |
| Interaction to Next Paint (INP) | < 200 ms |
| Animation JavaScript | ≈ 15 KB gzipped or less |

Images use `next/image` (AVIF/WebP, correct sizes, explicit dimensions); the
hero image is loaded with priority.

---

## 8. Images and placeholders

- **No invented photos, faculty images, results or claims.**
- Until approved real Academy images are provided, pages use **abstract,
  on-brand visual placeholders** (gradients, geometric and academic line art),
  clearly marked as placeholders in code and in the admin panel.
- Real images will be managed through the admin panel when that feature is
  built.

---

## 9. Admin panel motion

The admin panel uses the same colours, typography, radius and surface tokens,
with **minimal animation**:

- allowed: quick hover/focus transitions, short fades for dialogs, toasts and
  menus (`duration-quick` / `duration-base`);
- not used: scroll reveals, parallax, floating elements, staggered entrances,
  animated backgrounds, heavy glass blur on data tables.

Speed and clarity take priority over decoration.

---

## 10. Consistency rules for all future pages

1. Use only the tokens in sections 3–5; never hard-code colours, durations or
   easings.
2. Build pages from the shared components in section 6.4; add new shared
   components rather than one-off effects.
3. Every new page is checked for: reduced motion, lite mode, keyboard use,
   contrast, and the performance budget.
4. Business requirements and the approved launch scope (Class 10 Mathematics
   and Science; CBSE, Telangana SSC, AP SSC) are unchanged by this design
   system.

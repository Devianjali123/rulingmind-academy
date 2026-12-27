# 0002 — Premium animated design system (Tailwind CSS v4, CSS-first motion)

| | |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-18 |
| Details | [docs/design-system.md](../design-system.md) |

## Context

The project owner requires RULINGMIND Academy to look like a premium, modern
2026 EdTech brand, explicitly **not** a basic template, ordinary
coaching-centre website or static page. Animation and visual experience are
design requirements: staggered hero entrance, animated gradients, subtle
floating academic elements, image reveals, scroll reveals with staggered
cards, parallax, glass cards, hover lift and zoom, gold-glow buttons, animated
navigation and smooth FAQ accordions.

At the same time the site must stay fast, readable, accessible and responsive,
including on mobile and low-powered devices, and animations must never delay
loading or hide content. The development laptop also has limited RAM, which
favours a small toolchain.

The styling approach (Tailwind CSS) was a pending decision from the Phase 1
plan.

## Decision

1. **Tailwind CSS v4** for styling. Brand, surface and motion tokens are
   defined once as CSS variables and shared by the public site and the admin
   panel.
2. **CSS-first animation.** Transitions, keyframes, native scroll-driven
   animations and a small in-house `IntersectionObserver` reveal helper cover
   most effects.
3. **Motion** (`motion` package) only where React-based animation is genuinely
   required: enter/exit of unmounting elements (mobile menu), shared layout
   indicators (active nav link, board switcher). Loaded via `LazyMotion` and
   configured with `reducedMotion="user"`.
4. **No other animation libraries**; no WebGL, heavy 3D, autoplay video or
   continuous particle effects.
5. Animate mainly **`transform` and `opacity`**, with one shared set of
   duration and easing tokens.
6. **Accessibility and performance safeguards** are mandatory:
   `prefers-reduced-motion`, a lite mode for mobile/low-powered devices,
   content visible without JavaScript, and a mobile performance budget
   (LCP < 2.5 s, CLS < 0.1, INP < 200 ms, Lighthouse ≥ 90).
7. **Public website:** full premium animated design.
   **Admin panel:** same branding, minimal animation.
8. **Images:** abstract on-brand placeholders until the owner provides
   approved real Academy images. No invented photos or claims.
9. The design system applies to **all** current and future pages.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Motion for all animation | Larger JavaScript bundle and work on the main thread for effects CSS handles natively |
| GSAP / AOS / Lottie | Additional dependencies; not required for the planned effects |
| WebGL / 3D hero | Heavy on low-powered devices; conflicts with the performance budget |
| CSS Modules or plain CSS without Tailwind | Harder to share tokens consistently across many pages and the admin panel |

## Consequences

**Positive**

- Distinctive premium look with a consistent motion language.
- Small animation JavaScript; most effects run in CSS.
- One token system for the public site and the admin panel.

**Negative, and how we handle it**

| Concern | Mitigation |
|---|---|
| Animations could delay Largest Contentful Paint | Hero entrance is CSS-only, ≤ 600 ms, and the hero image is never hidden |
| Content hidden if JavaScript fails | Hidden-before-reveal state is applied only after the script loads |
| `backdrop-filter` blur is costly on weak GPUs | Solid fallback in lite mode and with `prefers-reduced-transparency` |
| Native scroll-driven animations and animated `<details>` are not in every browser | Feature detection with `@supports`; static or instant fallback |
| Gold on white fails contrast | Gold not used for body text on white |
| Animation overload | Shared tokens, max 6 staggered items, restrained distances, no bounce easing |

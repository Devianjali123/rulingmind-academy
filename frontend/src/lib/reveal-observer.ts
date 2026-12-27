/**
 * One shared IntersectionObserver for every <Reveal> element (cheaper than
 * one observer per element). Each element is revealed once, then unobserved.
 *
 * Stage 10 Item 5, PF2: the head script (lib/motion-mode.ts) creates this same
 * observer before React starts and watches every reveal element as soon as the
 * page has been read, so content already in view no longer waits for the page's
 * scripts to download and start. React then uses that observer; the options
 * below are shared by both, so what counts as "in view" is unchanged.
 */
export const REVEAL_ROOT_MARGIN = "0px 0px -10% 0px";
export const REVEAL_THRESHOLD = 0.12;

declare global {
  interface Window {
    /** The reveal observer started by the head script, when it could start one. */
    __rmReveal?: IntersectionObserver;
  }
}

let observer: IntersectionObserver | null = null;

function getObserver(): IntersectionObserver | null {
  if (typeof window === "undefined" || !("IntersectionObserver" in window)) return null;
  if (!observer) {
    observer =
      window.__rmReveal ??
      new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) {
              entry.target.setAttribute("data-revealed", "");
              observer?.unobserve(entry.target);
            }
          }
        },
        { rootMargin: REVEAL_ROOT_MARGIN, threshold: REVEAL_THRESHOLD },
      );
  }
  return observer;
}

/** Start watching an element; returns a cleanup function. */
export function observeReveal(element: Element): () => void {
  // Already revealed by the head script before React started: nothing left to do.
  if (element.hasAttribute("data-revealed")) return () => {};
  const io = getObserver();
  if (!io) {
    // No IntersectionObserver support: show immediately.
    element.setAttribute("data-revealed", "");
    return () => {};
  }
  io.observe(element);
  return () => io.unobserve(element);
}

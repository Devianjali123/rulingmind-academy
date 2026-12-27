import { REVEAL_ROOT_MARGIN, REVEAL_THRESHOLD } from "./reveal-observer";

/**
 * Runs in <head> before first paint (inlined by app/layout.tsx).
 *
 * Sets on <html>:
 *   data-js      - JavaScript is running, so scroll reveals may hide content
 *                  until it is revealed (never hidden without JavaScript).
 *   data-motion  - "reduced" (user prefers reduced motion),
 *                  "lite"    (phone / touch screen / very low-powered device),
 *                  "full"    (everything else).
 *
 * Then (Stage 10 Item 5, PF2) starts the shared scroll-reveal observer
 * (lib/reveal-observer.ts, same options) and, as soon as the page has been read
 * (DOMContentLoaded, which does not wait for the page's async scripts), watches
 * every reveal element. Content in view is revealed as before, with the same
 * fade, but without waiting for React to start. If anything here fails, the
 * <Reveal> components still start watching when React runs, and the CSS
 * fail-safe still shows everything after 2.5s.
 *
 * Kept as a plain string so it can be inlined without bundling.
 */
const MODE = `(function(){try{var d=document.documentElement,m="full",n=navigator,q=function(s){return window.matchMedia&&window.matchMedia(s).matches};d.setAttribute("data-js","");if(q("(prefers-reduced-motion: reduce)")){m="reduced"}else if(q("(max-width: 767px)")||q("(pointer: coarse)")||(n.hardwareConcurrency&&n.hardwareConcurrency<=4)||(n.deviceMemory&&n.deviceMemory<=2)){m="lite"}d.setAttribute("data-motion",m)}catch(e){}})();`;

const REVEAL = `(function(){try{if(!("IntersectionObserver" in window))return;var io=new IntersectionObserver(function(es){for(var i=0;i<es.length;i++){if(es[i].isIntersecting){es[i].target.setAttribute("data-revealed","");io.unobserve(es[i].target)}}},{rootMargin:${JSON.stringify(REVEAL_ROOT_MARGIN)},threshold:${REVEAL_THRESHOLD}});window.__rmReveal=io;document.addEventListener("DOMContentLoaded",function(){var l=document.querySelectorAll("[data-reveal]:not([data-revealed])");for(var i=0;i<l.length;i++)io.observe(l[i])})}catch(e){}})();`;

export const MOTION_MODE_SCRIPT = MODE + REVEAL;

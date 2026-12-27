"use client";

import { useEffect, useRef, type ComponentPropsWithoutRef } from "react";

/**
 * Wraps decorative looping animations and pauses them while the wrapper is
 * outside the viewport. An IntersectionObserver toggles data-offscreen; CSS
 * pauses `.float-symbol` and `.spin-slow` descendants (globals.css §6).
 * Lite and reduced-motion modes are handled separately in CSS.
 */
export function PauseOffscreen(props: ComponentPropsWithoutRef<"div">) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => {
      element.toggleAttribute("data-offscreen", !entry.isIntersecting);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return <div ref={ref} {...props} />;
}

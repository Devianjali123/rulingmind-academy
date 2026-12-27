"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Warn before unsaved changes are left behind:
 * - closing or refreshing the tab: the browser's own question;
 * - a link inside the console, or the Back button: our dialog.
 *
 * For the Back button an extra history entry with the same address is added
 * when the first change is made. Going back then first lands on the editor
 * itself, where the question can be asked. `fallback` is where Back leads when
 * the editor was the first screen of this tab.
 */
export function useUnsavedGuard(dirty: boolean, fallback: string) {
  const router = useRouter();
  const [leaving, setLeaving] = useState<(() => void) | null>(null);
  const dirtyNow = useRef(dirty);
  const extraEntry = useRef(false);
  const timer = useRef(0);

  useEffect(() => {
    dirtyNow.current = dirty;
    if (!dirty) return;
    if (!extraEntry.current) {
      window.history.pushState(null, "", window.location.href);
      extraEntry.current = true;
    }
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  /** Go to another screen without asking. Uses up the extra history entry. */
  const go = useCallback(
    (href: string) => {
      dirtyNow.current = false;
      if (extraEntry.current) router.replace(href);
      else router.push(href);
      extraEntry.current = false;
    },
    [router],
  );
  const ask = useCallback((href: string) => setLeaving(() => () => go(href)), [go]);

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (!dirtyNow.current || event.button !== 0) return;
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element ? event.target.closest("a") : null;
      if (!link?.href || (link.target && link.target !== "_self") || link.closest("[contenteditable]")) return;
      const url = new URL(link.href);
      if (url.origin !== window.location.origin || url.pathname === window.location.pathname) return;
      event.preventDefault();
      event.stopPropagation();
      ask(url.pathname + url.search);
    };
    const editor = window.location.pathname;
    const goBack = () => {
      window.history.back();
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => {
        if (window.location.pathname === editor) go(fallback);
      }, 1000);
    };
    const onBack = () => {
      // Still the editor's address: an extra entry, possibly from before a refresh.
      if (window.location.pathname !== editor) return;
      extraEntry.current = false;
      if (dirtyNow.current) setLeaving(() => goBack);
      else goBack();
    };
    // Before Next.js handles the click.
    window.addEventListener("click", onClick, true);
    window.addEventListener("popstate", onBack);
    return () => {
      window.removeEventListener("click", onClick, true);
      window.removeEventListener("popstate", onBack);
      window.clearTimeout(timer.current);
    };
  }, [ask, go, fallback]);

  const stay = useCallback(() => {
    if (!extraEntry.current) {
      window.history.pushState(null, "", window.location.href);
      extraEntry.current = true;
    }
    setLeaving(null);
  }, []);
  const leave = useCallback(() => {
    dirtyNow.current = false;
    setLeaving(null);
    leaving?.();
  }, [leaving]);

  return { asking: leaving !== null, ask, stay, leave, go };
}

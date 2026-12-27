/** Lets keyboard users jump past navigation. Pages put id="main-content" on <main>. */
export function SkipLink() {
  return (
    <a
      href="#main-content"
      className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-full focus:bg-navy focus:px-5 focus:py-3 focus:text-sm focus:font-semibold focus:text-white focus:shadow-raised"
    >
      Skip to main content
    </a>
  );
}

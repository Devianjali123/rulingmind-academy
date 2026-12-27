import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { MobileMenu } from "@/components/site/MobileMenu";
import { NavLinks } from "@/components/site/NavLinks";
import { Wordmark } from "@/components/site/Wordmark";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { studentLogin } from "@/content/navigation";

/** Sticky navy glass header, identical on every public page. */
export function SiteHeader() {
  return (
    <header data-tone="dark" className="glass-nav sticky top-0 z-40 text-white">
      <div aria-hidden="true" className="rule-gold h-px opacity-60" />
      <Container size="wide" className="relative flex h-18 items-center justify-between gap-4">
        {/* Named by its visible words plus ": home" for screen readers (WCAG 2.5.3, label in name). */}
        <Link href="/" className="shrink-0 rounded-lg">
          <Wordmark />
          <span className="sr-only">: home</span>
        </Link>

        <NavLinks />

        <div className="flex items-center gap-3">
          <a
            href={studentLogin.href}
            rel="noopener noreferrer"
            className={buttonClasses("primary", "md", "whitespace-nowrap max-sm:hidden")}
          >
            <span className="relative inline-flex items-center gap-2">
              {studentLogin.label}
              <Icon name="external" className="size-4" />
            </span>
          </a>
          <MobileMenu />
        </div>
      </Container>
    </header>
  );
}

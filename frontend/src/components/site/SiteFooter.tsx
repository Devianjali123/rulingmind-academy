import { Icon } from "@/components/illustrations/Icons";
import { FooterLink } from "@/components/site/FooterLink";
import { Wordmark } from "@/components/site/Wordmark";
import { Container } from "@/components/ui/Container";
import { footer, studentLogin, visibleLinks } from "@/content/navigation";
import { site } from "@/lib/site";

const linkClass =
  "inline-flex items-center gap-1.5 text-sm text-white/70 transition-colors duration-[var(--motion-base)] hover:text-gold-light";

/** Multi-column footer shared by every public page. No contact details until approved. */
export function SiteFooter() {
  return (
    <footer data-tone="dark" className="relative isolate overflow-hidden bg-navy-950 text-white">
      <div aria-hidden="true" className="rule-gold h-px opacity-70" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 right-[-10%] -z-10 size-[28rem] rounded-full bg-blue-deep/40 blur-3xl"
      />

      <Container size="wide" className="section-y-compact">
        <div className="grid grid-cols-2 gap-x-6 gap-y-9 md:grid-cols-4 lg:grid-cols-[1.3fr_1fr_1fr_1fr_1fr] lg:gap-10">
          <div className="col-span-2 max-w-sm md:col-span-4 lg:col-span-1">
            <Wordmark />
            <p className="mt-5 font-display text-lg text-gold-light italic">{site.tagline}</p>
            <p className="mt-4 text-sm leading-relaxed text-white/65">{footer.description}</p>
          </div>

          {[...footer.columns]
            .sort((a, b) => a.order - b.order)
            .map((column) => (
              <nav key={column.heading} aria-label={`Footer: ${column.heading}`}>
                <h2 className="font-sans text-xs font-semibold tracking-[0.18em] text-gold-light uppercase">
                  {column.heading}
                </h2>
                <ul className="mt-4 space-y-2.5">
                  {visibleLinks(column.links).map((link) => (
                    <li key={link.href}>
                      <FooterLink href={link.href} className={linkClass}>
                        {link.label}
                      </FooterLink>
                    </li>
                  ))}
                </ul>
              </nav>
            ))}

          <div>
            <h2 className="font-sans text-xs font-semibold tracking-[0.18em] text-gold-light uppercase">
              {studentLogin.label}
            </h2>
            <ul className="mt-4 space-y-2.5">
              <li>
                <a href={studentLogin.href} rel="noopener noreferrer" className={linkClass}>
                  Learning portal
                  <Icon name="external" className="size-3.5" />
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-8 flex flex-col gap-4 border-t border-white/10 pt-6 text-sm text-white/60 sm:flex-row sm:items-center sm:justify-between">
          <p>{footer.copyright}</p>
          <nav aria-label="Legal">
            <ul className="flex gap-6">
              {visibleLinks(footer.legal).map((link) => (
                <li key={link.href}>
                  <FooterLink href={link.href} className="transition-colors hover:text-gold-light">
                    {link.label}
                  </FooterLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </Container>
    </footer>
  );
}

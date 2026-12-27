import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { studentLogin } from "@/content/navigation";

/**
 * Full-width navy and gold call-to-action band: internal links plus the
 * external Student Login (https://learn.rulingmind.com). No forms.
 */
export function CtaBand({
  id,
  eyebrow,
  heading,
  text,
  links,
  portalText,
}: {
  id: string;
  eyebrow: string;
  heading: string;
  text: string;
  links: readonly { label: string; href: string }[];
  portalText?: string;
}) {
  return (
    <section
      data-tone="dark"
      aria-labelledby={id}
      className="hero-sheen section-y-compact relative isolate overflow-hidden bg-brand-gradient text-white"
    >
      <div aria-hidden="true" className="rule-gold absolute inset-x-0 top-0 h-px" />
      <div aria-hidden="true" className="absolute -top-32 right-[8%] -z-10 size-96 rounded-full bg-gold/25 blur-3xl" />
      <div aria-hidden="true" className="bg-grid-dark mask-fade absolute inset-0 -z-10" />
      <svg
        aria-hidden="true"
        viewBox="0 0 200 200"
        className="absolute -right-16 -bottom-40 -z-10 w-96 opacity-25"
        fill="none"
      >
        <circle cx="100" cy="100" r="96" stroke="#E3C27A" strokeWidth="1" />
        <circle cx="100" cy="100" r="70" stroke="#E3C27A" strokeWidth="1" strokeDasharray="3 6" />
        <circle cx="100" cy="100" r="44" stroke="#FFFFFF" strokeOpacity="0.5" strokeWidth="1" />
      </svg>

      <Container>
        <Reveal>
          <div className="grid items-center gap-8 lg:grid-cols-[1.1fr_0.9fr]">
            <div>
              <Eyebrow className="text-gold-light">{eyebrow}</Eyebrow>
              <h2 id={id} className="mt-2.5 text-[1.75rem] leading-tight font-semibold sm:text-[2.125rem]">
                {heading}
              </h2>
              <p className="mt-2.5 max-w-xl text-white/80 sm:text-lg">{text}</p>
              {links.length > 0 && (
                <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-6">
                  {/* Primary action: one prominent button */}
                  <Link href={links[0].href} className={buttonClasses("primary", "md", "w-fit")}>
                    <span className="relative inline-flex items-center gap-1.5">
                      {links[0].label}
                      <Icon name="arrow-right" className="size-4" />
                    </span>
                  </Link>
                  {/* Secondary actions: compact text links */}
                  {links.length > 1 && (
                    <ul className="flex flex-wrap gap-x-5 gap-y-2">
                      {links.slice(1).map((link) => (
                        <li key={link.href}>
                          <Link
                            href={link.href}
                            className="group inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-white/90 transition-colors hover:text-gold-light"
                          >
                            <span className="link-underline">{link.label}</span>
                            <Icon
                              name="arrow-right"
                              className="size-3.5 text-gold-light transition-transform group-hover:translate-x-0.5"
                            />
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            {portalText && (
              <div className="glass-dark rounded-card p-5 sm:p-6">
                <p className="text-white/85">{portalText}</p>
                <a
                  href={studentLogin.href}
                  rel="noopener noreferrer"
                  className={buttonClasses("primary", "md", "mt-4 w-full sm:w-auto")}
                >
                  <span className="relative inline-flex items-center gap-2">
                    {studentLogin.label}
                    <Icon name="external" className="size-4" />
                  </span>
                </a>
              </div>
            )}
          </div>
        </Reveal>
      </Container>
    </section>
  );
}

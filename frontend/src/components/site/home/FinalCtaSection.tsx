import { CtaBand } from "@/components/site/CtaBand";
import { home } from "@/content/home";

/** 11. Final Homepage CTA: Programmes, Class 10, Contact and Student Login. */
export function FinalCtaSection() {
  const { cta } = home;
  return (
    <CtaBand
      id="cta-heading"
      eyebrow={cta.eyebrow}
      heading={cta.heading}
      text={cta.text}
      links={cta.links}
      portalText={cta.portalText}
    />
  );
}

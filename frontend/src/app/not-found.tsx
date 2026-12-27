import type { Metadata } from "next";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Button } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { site } from "@/lib/site";
import { stagger } from "@/lib/stagger";

export const metadata: Metadata = {
  title: "Page not found",
};

/** Branded 404 for any URL that does not exist. No academic content or claims. */
export default function NotFound() {
  return (
    <main id="main-content">
      <Section tone="dark" className="flex min-h-dvh items-center">
        <BackgroundOrbs />
        <Container size="narrow" className="text-center">
          <div className="animate-entrance" style={stagger(0)}>
            <Eyebrow className="justify-center text-gold-light">{site.name}</Eyebrow>
          </div>
          <h1 className="animate-entrance mt-6 text-4xl font-semibold sm:text-6xl" style={stagger(1)}>
            Page <span className="text-gold-gradient">not found</span>
          </h1>
          <p className="animate-entrance mx-auto mt-6 max-w-xl text-lg text-white/80" style={stagger(2)}>
            Sorry, the page you requested could not be found. It may have been moved, or the
            address may be incorrect.
          </p>
          <div className="animate-entrance mt-10" style={stagger(3)}>
            <Button href="/" size="lg">
              Go to the homepage
            </Button>
          </div>
          <p
            className="animate-entrance mt-10 font-display text-xl text-gold-light italic"
            style={stagger(4)}
          >
            {site.tagline}
          </p>
        </Container>
      </Section>
    </main>
  );
}

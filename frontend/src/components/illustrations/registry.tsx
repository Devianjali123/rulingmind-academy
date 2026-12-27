import type { ComponentType } from "react";

import { AboutArtwork } from "@/components/illustrations/AboutArtwork";
import { AdmissionsArtwork } from "@/components/illustrations/AdmissionsArtwork";
import { ContactArtwork } from "@/components/illustrations/ContactArtwork";
import { FacultyArtwork } from "@/components/illustrations/FacultyArtwork";
import { FaqArtwork } from "@/components/illustrations/FaqArtwork";
import { MathematicsArtwork } from "@/components/illustrations/MathematicsArtwork";
import { ProgrammesArtwork } from "@/components/illustrations/ProgrammesArtwork";
import { ScienceArtwork } from "@/components/illustrations/ScienceArtwork";
import { TeachingArtwork } from "@/components/illustrations/TeachingArtwork";
import type { CmsImage, IllustrationName } from "@/content/types";
import { cn } from "@/lib/cn";

/**
 * Named illustrations that content files (and later the Admin CMS) can
 * choose by name. When uploaded images are supported, CmsImage can gain a
 * `src` and this component will render it instead.
 */
const illustrations: Record<IllustrationName, ComponentType<{ className?: string }>> = {
  about: AboutArtwork,
  programmes: ProgrammesArtwork,
  mathematics: MathematicsArtwork,
  science: ScienceArtwork,
  teaching: TeachingArtwork,
  admissions: AdmissionsArtwork,
  contact: ContactArtwork,
  faq: FaqArtwork,
  faculty: FacultyArtwork,
};

export function CmsIllustration({ image, className }: { image: CmsImage; className?: string }) {
  const Artwork = illustrations[image.illustration];
  const artwork = <Artwork className={cn("mx-auto max-w-sm rounded-[26px] shadow-floating lg:max-w-md", className)} />;
  // Decorative artwork is aria-hidden inside each component; meaningful
  // artwork gets a labelled figure.
  return image.alt ? (
    <figure role="img" aria-label={image.alt}>
      {artwork}
    </figure>
  ) : (
    artwork
  );
}

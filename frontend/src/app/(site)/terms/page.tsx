import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { LegalPlaceholderPage } from "@/components/site/LegalPlaceholderPage";
import { legalPages } from "@/content/legal";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: legalPages.terms.title,
  description: legalPages.terms.pendingText,
};

function OwnTermsPage() {
  return <LegalPlaceholderPage id="terms" />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/terms", ownMetadata);

export default function TermsPage() {
  return (
    <CmsOr path="/terms">
      <OwnTermsPage />
    </CmsOr>
  );
}

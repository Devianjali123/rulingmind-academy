import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { LegalPlaceholderPage } from "@/components/site/LegalPlaceholderPage";
import { legalPages } from "@/content/legal";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: legalPages["privacy-policy"].title,
  description: legalPages["privacy-policy"].pendingText,
};

function OwnPrivacyPolicyPage() {
  return <LegalPlaceholderPage id="privacy-policy" />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/privacy-policy", ownMetadata);

export default function PrivacyPolicyPage() {
  return (
    <CmsOr path="/privacy-policy">
      <OwnPrivacyPolicyPage />
    </CmsOr>
  );
}

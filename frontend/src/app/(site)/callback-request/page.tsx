import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { FormPage } from "@/components/site/FormPage";
import { callbackPage } from "@/content/pages/forms";

// noindex and the description are inherited from the root layout.
const ownMetadata: Metadata = { title: callbackPage.meta.title };

function OwnCallbackRequestPage() {
  return <FormPage page={callbackPage} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/callback-request", ownMetadata);

export default function CallbackRequestPage() {
  return (
    <CmsOr path="/callback-request">
      <OwnCallbackRequestPage />
    </CmsOr>
  );
}

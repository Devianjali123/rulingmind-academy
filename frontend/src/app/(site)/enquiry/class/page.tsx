import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { FormPage } from "@/components/site/FormPage";
import { classEnquiryPage } from "@/content/pages/forms";

// noindex and the description are inherited from the root layout.
const ownMetadata: Metadata = { title: classEnquiryPage.meta.title };

function OwnClassEnquiryPage() {
  return <FormPage page={classEnquiryPage} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/enquiry/class", ownMetadata);

export default function ClassEnquiryPage() {
  return (
    <CmsOr path="/enquiry/class">
      <OwnClassEnquiryPage />
    </CmsOr>
  );
}

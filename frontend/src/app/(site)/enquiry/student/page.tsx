import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { FormPage } from "@/components/site/FormPage";
import { studentEnquiryPage } from "@/content/pages/forms";

// noindex and the description are inherited from the root layout.
const ownMetadata: Metadata = { title: studentEnquiryPage.meta.title };

function OwnStudentEnquiryPage() {
  return <FormPage page={studentEnquiryPage} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/enquiry/student", ownMetadata);

export default function StudentEnquiryPage() {
  return (
    <CmsOr path="/enquiry/student">
      <OwnStudentEnquiryPage />
    </CmsOr>
  );
}

import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { FormPage } from "@/components/site/FormPage";
import { courseEnquiryPage } from "@/content/pages/forms";

// noindex and the description are inherited from the root layout.
const ownMetadata: Metadata = { title: courseEnquiryPage.meta.title };

function OwnCourseEnquiryPage() {
  return <FormPage page={courseEnquiryPage} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/enquiry/course", ownMetadata);

export default function CourseEnquiryPage() {
  return (
    <CmsOr path="/enquiry/course">
      <OwnCourseEnquiryPage />
    </CmsOr>
  );
}

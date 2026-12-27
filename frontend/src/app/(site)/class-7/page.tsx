import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { ClassPage } from "@/components/site/ClassPage";
import { classPage } from "@/content/classes";

const page = classPage(7);

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: page.title,
  description: page.intro,
};

/** /class-7: shared class page template (all classes are presented equally). */
function OwnClass7Page() {
  return <ClassPage classNumber={7} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/class-7", ownMetadata);

export default function Class7Page() {
  return (
    <CmsOr path="/class-7">
      <OwnClass7Page />
    </CmsOr>
  );
}

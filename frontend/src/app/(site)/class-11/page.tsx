import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { ClassPage } from "@/components/site/ClassPage";
import { classPage } from "@/content/classes";

const page = classPage(11);

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: page.title,
  description: page.intro,
};

/** /class-11: shared class page template (all classes are presented equally). */
function OwnClass11Page() {
  return <ClassPage classNumber={11} />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/class-11", ownMetadata);

export default function Class11Page() {
  return (
    <CmsOr path="/class-11">
      <OwnClass11Page />
    </CmsOr>
  );
}

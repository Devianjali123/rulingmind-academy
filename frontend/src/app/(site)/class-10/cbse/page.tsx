import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { BoardPage, getBoard } from "@/components/site/BoardPage";

const { board, page } = getBoard("cbse");

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: `${board.name} Class 10`,
  description: page.intro,
};

function OwnCbseClass10Page() {
  return <BoardPage id="cbse" />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/class-10/cbse", ownMetadata);

export default function CbseClass10Page() {
  return (
    <CmsOr path="/class-10/cbse">
      <OwnCbseClass10Page />
    </CmsOr>
  );
}

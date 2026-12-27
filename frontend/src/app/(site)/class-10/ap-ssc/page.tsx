import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { BoardPage, getBoard } from "@/components/site/BoardPage";

const { board, page } = getBoard("ap-ssc");

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: `${board.name} Class 10`,
  description: page.intro,
};

function OwnApSscClass10Page() {
  return <BoardPage id="ap-ssc" />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/class-10/ap-ssc", ownMetadata);

export default function ApSscClass10Page() {
  return (
    <CmsOr path="/class-10/ap-ssc">
      <OwnApSscClass10Page />
    </CmsOr>
  );
}

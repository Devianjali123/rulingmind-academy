import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { BoardPage, getBoard } from "@/components/site/BoardPage";

const { board, page } = getBoard("telangana-ssc");

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: `${board.name} Class 10`,
  description: page.intro,
};

function OwnTelanganaSscClass10Page() {
  return <BoardPage id="telangana-ssc" />;
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/class-10/telangana-ssc", ownMetadata);

export default function TelanganaSscClass10Page() {
  return (
    <CmsOr path="/class-10/telangana-ssc">
      <OwnTelanganaSscClass10Page />
    </CmsOr>
  );
}

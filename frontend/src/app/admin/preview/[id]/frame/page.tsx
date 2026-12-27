import { PreviewFrame } from "@/components/admin/preview/PreviewFrame";
import { SiteFooter } from "@/components/site/SiteFooter";
import { SiteHeader } from "@/components/site/SiteHeader";

/**
 * The page shown inside the preview screen, with the header and footer of the
 * website. It holds no page content: the preview screen sends it. This is the
 * only admin address that may be shown in a frame, and only by this website
 * (see proxy.ts).
 */
export default function AdminPreviewFramePage() {
  return <PreviewFrame header={<SiteHeader />} footer={<SiteFooter />} />;
}

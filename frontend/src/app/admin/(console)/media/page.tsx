import type { Metadata } from "next";

import { MediaModule } from "@/components/admin/media/MediaModule";

export const metadata: Metadata = { title: "Media" };

export default function AdminMediaPage() {
  return <MediaModule />;
}

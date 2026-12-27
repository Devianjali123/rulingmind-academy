"use client";

import { EmptyState } from "@/components/admin/ui";
import { recordSpec } from "@/lib/admin/academics";

import { RecordsModule } from "./RecordsModule";

export function RecordsScreen({ records }: { records: string }) {
  const spec = recordSpec(records);
  return spec ? <RecordsModule key={spec.key} resource={spec.key} /> : <EmptyState title="There is nothing at this address" />;
}

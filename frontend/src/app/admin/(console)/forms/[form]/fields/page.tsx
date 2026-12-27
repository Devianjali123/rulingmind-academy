import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { FormFieldsModule } from "@/components/admin/forms/FormFieldsModule";

export const metadata: Metadata = { title: "Form fields" };

/** The field list of one website form (Form Field Manager). */
export default function AdminFormFieldsPage({ params }: PageProps<"/admin/forms/[form]/fields">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading the form fields…" />}>
      {params.then(({ form }) => (
        <FormFieldsModule form={form} />
      ))}
    </Suspense>
  );
}

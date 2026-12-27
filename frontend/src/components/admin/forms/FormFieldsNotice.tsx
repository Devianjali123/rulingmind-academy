import Link from "next/link";

import { linkButton } from "@/components/admin/cms";
import { Panel } from "@/components/admin/ui";
import type { PageDocument } from "@/lib/admin/editor";
import { fieldChanges, type FieldItem } from "@/lib/admin/formFields";

/** The form of a page and its field list (an absent list is the form as built in code). */
function formFields(document: PageDocument | null | undefined): { form: string; fields: FieldItem[] } | null {
  const section = document?.sections.find((item) => item.type === "form_section");
  const content = section?.content as { form?: unknown; fields?: unknown } | undefined;
  if (!content || typeof content.form !== "string") return null;
  return { form: content.form, fields: Array.isArray(content.fields) ? (content.fields as FieldItem[]) : [] };
}

/**
 * On the review screen: the form's field list is not part of the section-by-section
 * comparison (it has its own screen), so a change to it is shown here, with a link.
 */
export function FormFieldsNotice({
  draft,
  base,
  since,
}: {
  draft: PageDocument;
  base: PageDocument | null;
  since: string | null | undefined;
}) {
  const now = formFields(draft);
  if (!now) return null;
  const before = formFields(base)?.fields ?? [];
  if (JSON.stringify(before) === JSON.stringify(now.fields)) return null;
  const changes = fieldChanges(before.length ? before : null, now.fields);
  return (
    <Panel
      title="Form fields changed"
      description={`The field list of this form differs from ${since ?? "the earlier version"}. Check it before approving or publishing.`}
      actions={
        <Link href={`/admin/forms/${now.form}/fields`} className={linkButton}>
          See the form fields
        </Link>
      }
    >
      <ul className="flex list-disc flex-col gap-1 pl-5 text-sm text-navy">
        {(changes.length ? changes : ["The field list was added or rearranged."]).map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </Panel>
  );
}

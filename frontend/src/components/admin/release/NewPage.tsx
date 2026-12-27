"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { AdminButton, Alert, ConfirmDialog, SelectField, TextField, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { sortPages, type PageRow } from "@/lib/admin/cms";
import { addressFrom } from "@/lib/admin/release";

type Created = PageRow & { leftOut: string[] };

/** Super Admin: a new page, empty or with an independent copy of another page's sections. */
export function NewPage({ pages }: { pages: PageRow[] }) {
  const router = useRouter();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [address, setAddress] = useState<string | null>(null); // null: follows the name
  const [source, setSource] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<AdminApiError | null>(null);
  const [created, setCreated] = useState<Created | null>(null);
  const path = address ?? (title.trim() ? addressFrom(title) : "");

  const start = () => {
    setTitle("");
    setAddress(null);
    setSource("");
    setError(null);
    setCreated(null);
    setOpen(true);
  };
  const create = async () => {
    // Next.js keeps this screen, so the window is closed before leaving it.
    const edit = (page: Created) => {
      setOpen(false);
      router.push(`/admin/pages/${page.id}/edit`);
    };
    if (created) return edit(created);
    setBusy(true);
    setError(null);
    try {
      const page = await adminApi<Created>("cms/pages", {
        method: "POST",
        body: { title, path, ...(source && { copyFrom: Number(source) }) },
      });
      if (page.leftOut.length) setCreated(page);
      else {
        toast(`${page.title} was created as a draft. Nothing was published.`);
        edit(page);
      }
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem : new AdminApiError(0, null));
    }
    setBusy(false);
  };
  return (
    <>
      <AdminButton tone="primary" onClick={start}>
        New page
      </AdminButton>
      <ConfirmDialog
        open={open}
        title={created ? `${created.title} was created` : "New page"}
        confirmLabel={created ? "Open in the editor" : "Create page"}
        cancelLabel={created ? "Close" : "Cancel"}
        tone="primary"
        busy={busy}
        confirmDisabled={!title.trim() || !path}
        onConfirm={() => void create()}
        onCancel={() => {
          setOpen(false);
          if (created) router.push(`/admin/pages/${created.id}`);
        }}
      >
        {created ? (
          <div className="flex flex-col gap-2">
            <p>The sections were copied as a separate draft. Nothing was published.</p>
            <p>Not copied, because they belong only to the original kind of page: {created.leftOut.join(", ")}.</p>
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            <p>The page starts as a draft. Visitors see it only after it is published and the website is connected to this console.</p>
            <TextField label="Page name" value={title} onChange={setTitle} maxLength={120} autoComplete="off" error={error?.fields.title?.[0]} />
            <TextField
              label="Address"
              value={path}
              onChange={setAddress}
              maxLength={200}
              autoComplete="off"
              autoCapitalize="off"
              spellCheck={false}
              placeholder="/open-day"
              help="Small letters, numbers and hyphens. It cannot be changed after the page has been published."
              error={error?.fields.path?.[0]}
            />
            <SelectField
              label="Start with"
              value={source}
              onChange={setSource}
              options={[
                { value: "", label: "An empty page" },
                ...sortPages(pages).map((page) => ({ value: String(page.id), label: `A copy of ${page.title} (${page.path})` })),
              ]}
              help={source ? "The copy is independent: the original page does not change. Every copied section starts as draft wording." : undefined}
            />
            {error && !Object.keys(error.fields).length && <Alert tone="error">{error.message}</Alert>}
          </div>
        )}
      </ConfirmDialog>
    </>
  );
}

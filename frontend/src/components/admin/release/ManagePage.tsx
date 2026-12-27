"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Pending } from "@/components/admin/cms";
import { AdminButton, Alert, ConfirmDialog, Panel, TextField, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError, type AdminUser } from "@/lib/admin/api";
import { useAdminData, type PageRecord } from "@/lib/admin/cms";
import type { Checks } from "@/lib/admin/release";

import { LinkList } from "./LinkList";
import { Understood } from "./Understood";

type Action = "details" | "unpublish" | "delete";

/** Custom pages only: name and address, unpublishing and permanent deletion. */
export function ManagePage({
  page,
  permissions,
  onChanged,
}: {
  page: PageRecord;
  permissions: AdminUser["permissions"];
  onChanged: () => void;
}) {
  const router = useRouter();
  const toast = useToast();
  const { data: checks, error: loadError, reload } = useAdminData<Checks>(`cms/pages/${page.id}/checks`);
  const [action, setAction] = useState<Action | null>(null);
  const [title, setTitle] = useState("");
  const [path, setPath] = useState("");
  const [understood, setUnderstood] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<AdminApiError | null>(null);

  const open = (next: Action) => {
    setTitle(page.title);
    setPath(next === "delete" ? "" : page.path);
    setUnderstood(false);
    setError(null);
    setAction(next);
  };
  const send = async () => {
    if (!checks || !action) return;
    setBusy(true);
    setError(null);
    const url = `cms/pages/${page.id}`;
    const { lockVersion } = page;
    try {
      if (action === "details") {
        await adminApi(url, { method: "PATCH", body: { lockVersion, title, path } });
        toast("The page details were saved.");
      } else if (action === "unpublish") {
        const confirmedLinks = checks.linkedFrom.map((link) => link.key);
        await adminApi(`${url}/unpublish`, { method: "POST", body: { lockVersion, confirmedLinks } });
        toast(`${page.title} is not published any more. Its draft and history are kept.`);
      } else {
        await adminApi(`${url}/delete`, { method: "POST", body: { lockVersion, path } });
        toast(`${page.title} was deleted permanently.`);
      }
      setAction(null); // also before leaving: Next.js keeps this screen
      if (action === "delete") router.push("/admin/pages");
      else onChanged();
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem : new AdminApiError(0, null));
      setUnderstood(false);
      reload(); // the links may have changed meanwhile
    }
    setBusy(false);
  };

  const links = checks?.linkedFrom ?? [];
  const published = checks?.wasPublished ?? false;
  const problem = error && !Object.keys(error.fields).length && <Alert tone="error">{error.message}</Alert>;
  const common = { busy, onConfirm: () => void send(), onCancel: () => setAction(null) };
  const address = { onChange: setPath, value: path, autoComplete: "off", autoCapitalize: "off", spellCheck: false, error: error?.fields.path?.[0] };
  return (
    <Panel title="Manage this page" description="For custom pages and new subject pages. The core pages and Classes 6–12 always stay.">
      {!checks && <Pending error={loadError} label="Checking links…" />}
      {checks && (
        <div className="flex flex-col gap-4 text-sm text-slate-text">
          <div className="flex flex-wrap gap-2">
            {permissions.managePages && (
              <AdminButton tone="outline" onClick={() => open("details")}>
                Change name or address
              </AdminButton>
            )}
            {permissions.publishContent && page.isPublished && (
              <AdminButton tone="outline" onClick={() => open("unpublish")}>
                Unpublish
              </AdminButton>
            )}
            {permissions.managePages && (
              <AdminButton tone="danger" disabled={published || links.length > 0} onClick={() => open("delete")} aria-describedby="page-deletion">
                Delete permanently
              </AdminButton>
            )}
          </div>
          <p id="page-deletion">
            {published
              ? "This page has been published, so it cannot be deleted. It can be unpublished instead, and its history is kept."
              : links.length
                ? "Other pages or menus link to this page, so it cannot be deleted until these links are removed."
                : "No other page or menu links to this page."}
          </p>
          {links.length > 0 && (
            <div className="flex flex-col gap-2">
              <p className="font-semibold text-navy">Linked from</p>
              <LinkList links={links} />
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        {...common}
        open={action === "details"}
        title={`Change ${page.title}`}
        confirmLabel="Save details"
        confirmDisabled={!title.trim() || !path}
      >
        <div className="flex flex-col gap-4">
          <TextField label="Page name" value={title} onChange={setTitle} maxLength={120} autoComplete="off" error={error?.fields.title?.[0]} />
          <TextField
            {...address}
            label="Address"
            maxLength={200}
            disabled={published}
            help={published ? "The address is fixed because this page has been published." : "Small letters, numbers and hyphens."}
          />
          {path !== page.path && links.length > 0 && (
            <div className="flex flex-col gap-2">
              <p>These links still use the old address. Update them in the editor afterwards.</p>
              <LinkList links={links} />
            </div>
          )}
          {problem}
        </div>
      </ConfirmDialog>

      <ConfirmDialog
        {...common}
        open={action === "unpublish"}
        title={`Unpublish ${page.title}?`}
        confirmLabel="Unpublish"
        tone="danger"
        confirmDisabled={!checks || !understood}
      >
        <div className="flex flex-col gap-4">
          <p>
            Visitors could no longer open {page.path} once the website uses this console. The draft and every version are kept, and you can
            publish the page again.
          </p>
          {links.length > 0 && (
            <div className="flex flex-col gap-2">
              <p className="font-semibold text-navy">
                {links.length === 1 ? "1 page or menu links" : `${links.length} pages or menus link`} to this page. These links would lead
                nowhere:
              </p>
              <LinkList links={links} />
            </div>
          )}
          <Understood checked={understood} onChange={setUnderstood}>
            {links.length ? "I have seen these links and want to unpublish this page anyway." : "I want to unpublish this page."}
          </Understood>
          {problem}
        </div>
      </ConfirmDialog>

      <ConfirmDialog
        {...common}
        open={action === "delete"}
        title={`Delete ${page.title} permanently?`}
        confirmLabel="Delete permanently"
        tone="danger"
        confirmDisabled={path !== page.path}
      >
        <div className="flex flex-col gap-4">
          <p>The page, its draft and its whole history are deleted. This cannot be undone. Images stay in the Media Library.</p>
          <TextField {...address} label={`Type ${page.path} to confirm`} />
          {problem}
        </div>
      </ConfirmDialog>
    </Panel>
  );
}

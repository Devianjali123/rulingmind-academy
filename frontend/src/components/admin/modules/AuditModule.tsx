"use client";

import { useEffect, useState } from "react";

import { AuditTable } from "@/components/admin/modules/AuditTable";
import { AdminButton, Alert, PageTitle, Panel, SelectField, Spinner } from "@/components/admin/ui";
import { adminApi, AdminApiError, type AuditPage } from "@/lib/admin/api";

export function AuditModule() {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const [outcome, setOutcome] = useState("");
  const [data, setData] = useState<AuditPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    const params = new URLSearchParams({ page: String(page) });
    if (action) params.set("action", action);
    if (outcome) params.set("outcome", outcome);
    adminApi<AuditPage>(`audit?${params}`)
      .then((value) => {
        if (!alive) return;
        setData(value);
        setError(null);
      })
      .catch((err) => alive && setError(err instanceof AdminApiError ? err.message : "Could not load the audit log."))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [page, action, outcome]);

  const actionOptions = [
    { value: "", label: "All events" },
    ...Object.entries(data?.actions ?? {}).map(([value, label]) => ({ value, label })),
  ];

  const change = (setter: (v: string) => void) => (value: string) => {
    setLoading(true);
    setPage(1);
    setter(value);
  };

  return (
    <>
      <PageTitle
        title="Audit log"
        description={
          data?.scope === "own"
            ? "Your own Admin Console activity. Events are kept for one year. IP addresses are not recorded."
            : "Every Admin Console event. Events are kept for one year. IP addresses are not recorded."
        }
      />
      <Panel>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <SelectField label="Event" value={action} onChange={change(setAction)} options={actionOptions} />
          <SelectField
            label="Result"
            value={outcome}
            onChange={change(setOutcome)}
            options={[
              { value: "", label: "All results" },
              { value: "success", label: "Success" },
              { value: "failure", label: "Failed" },
              { value: "denied", label: "Denied" },
            ]}
          />
        </div>
      </Panel>
      <Panel
        title={data ? `${data.total} event${data.total === 1 ? "" : "s"}` : "Events"}
        actions={loading ? <Spinner className="text-gold" /> : undefined}
      >
        {error && <Alert tone="error">{error}</Alert>}
        {data && (
          <>
            <AuditTable
              events={data.results}
              emptyTitle={action || outcome ? "No events match these filters" : "No events recorded yet"}
            />
            {data.pages > 1 && (
              <nav aria-label="Audit log pages" className="mt-4 flex items-center justify-between gap-3">
                <AdminButton
                  tone="outline"
                  disabled={page <= 1 || loading}
                  onClick={() => {
                    setLoading(true);
                    setPage((p) => p - 1);
                  }}
                >
                  Previous
                </AdminButton>
                <p className="text-sm text-slate-text">
                  Page {data.page} of {data.pages}
                </p>
                <AdminButton
                  tone="outline"
                  disabled={page >= data.pages || loading}
                  onClick={() => {
                    setLoading(true);
                    setPage((p) => p + 1);
                  }}
                >
                  Next
                </AdminButton>
              </nav>
            )}
          </>
        )}
      </Panel>
    </>
  );
}

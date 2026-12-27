"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { readOptions, type FormOptions } from "./choices";
import type { FormKind } from "./definitions";

/**
 * Talks to the Django form API through the same-origin /api proxy.
 *
 * - Starts in "loading", then asks GET /api/forms/config/ whether live
 *   submissions are enabled, and only then GET /api/forms/options/ for the
 *   choices. Until the backend says so the form stays read-only ("disabled");
 *   if the backend or the choices cannot be read it shows "unavailable".
 *   Nothing is ever sent in those states.
 * - One submission at a time, and one saved copy per form token (the server
 *   refuses repeats).
 * - Success is shown ONLY after the backend answers 201 with a reference, or
 *   409 "duplicate" with the reference of the copy it already saved.
 * - No cookies, no third parties, nothing logged; submitted values never go
 *   into the URL.
 */
export type FormPhase = "loading" | "disabled" | "unavailable" | "ready" | "submitting" | "success";

type ServerErrors = Record<string, string>;

const LOAD_TIMEOUT = 15_000;

async function getJson(address: string): Promise<Record<string, unknown>> {
  const response = await fetch(address, {
    cache: "no-store",
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(LOAD_TIMEOUT),
  });
  if (!response.ok) throw new Error("unavailable");
  return (await response.json()) as Record<string, unknown>;
}

export function useFormSubmission(form: FormKind) {
  const [phase, setPhase] = useState<FormPhase>("loading");
  const [options, setOptions] = useState<FormOptions | null>(null);
  const [reference, setReference] = useState("");
  const [errorKey, setErrorKey] = useState<string | null>(null);
  const [serverErrors, setServerErrors] = useState<ServerErrors>({});
  const token = useRef("");
  /** Set at once, before React draws again, so a double click cannot send twice. */
  const sending = useRef(false);

  const load = useCallback(async () => {
    try {
      const config = await getJson("/api/forms/config");
      if (config.enabled !== true || typeof config.token !== "string" || !config.token) {
        token.current = "";
        setPhase("disabled");
        return;
      }
      const choices = readOptions(await getJson("/api/forms/options"));
      if (!choices) throw new Error("unavailable");
      token.current = config.token;
      setOptions(choices);
      setPhase("ready");
    } catch {
      token.current = "";
      setPhase("unavailable");
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      if (active) await load();
    })();
    return () => {
      active = false;
    };
  }, [load]);

  const send = useCallback(
    async (payload: Record<string, unknown>, honeypot: string) => {
      setPhase("submitting");
      setErrorKey(null);
      setServerErrors({});
      let response: Response;
      try {
        response = await fetch(`/api/forms/${form}`, {
          method: "POST",
          cache: "no-store",
          headers: { "Content-Type": "application/json", Accept: "application/json", "X-Academy-Form": "1" },
          body: JSON.stringify({ ...payload, website: honeypot, form_token: token.current }),
        });
      } catch {
        setErrorKey("network");
        setPhase("ready");
        return false;
      }

      let body: { status?: string; reference?: string; errors?: Record<string, string[]> } = {};
      try {
        body = await response.json();
      } catch {
        body = {};
      }

      if (response.status === 201 && body.status === "received" && typeof body.reference === "string") {
        setReference(body.reference);
        setPhase("success");
        return true;
      }

      // Already received with this form token (for example a resend after a lost
      // reply): the server returns the saved copy's reference, so show that one.
      if (response.status === 409 && body.status === "duplicate" && typeof body.reference === "string") {
        setReference(body.reference);
        setPhase("success");
        return true;
      }
      if (body.status === "duplicate") {
        // Still being saved, or the reference is unknown: ask for a fresh token
        // and say the submission could not be accepted (no new wording needed).
        setErrorKey("rejected");
        await load();
        return false;
      }

      if (body.status === "disabled") {
        setErrorKey("disabled");
        setPhase("disabled");
        return false;
      }
      if (body.status === "invalid" && body.errors) {
        const mapped: ServerErrors = {};
        for (const [field, messages] of Object.entries(body.errors)) {
          if (Array.isArray(messages) && typeof messages[0] === "string") mapped[field] = messages[0];
        }
        setServerErrors(mapped);
      }
      setErrorKey(body.status && body.status !== "received" ? body.status : "error");
      // A rejected token may have expired: fetch a fresh one for the next try.
      if (body.status === "rejected" || body.status === "forbidden") await load();
      else setPhase("ready");
      return false;
    },
    [form, load],
  );

  const submit = useCallback(
    async (payload: Record<string, unknown>, honeypot: string) => {
      if (sending.current) return false;
      sending.current = true;
      try {
        return await send(payload, honeypot);
      } finally {
        sending.current = false;
      }
    },
    [send],
  );

  /** The person is correcting this field: the server's answer about it no longer applies. */
  const clearServerError = useCallback((field: string) => {
    setServerErrors((current) => (current[field] ? { ...current, [field]: "" } : current));
  }, []);

  const startAgain = useCallback(async () => {
    setReference("");
    setErrorKey(null);
    setServerErrors({});
    setPhase("loading");
    await load();
  }, [load]);

  return { phase, options, reference, errorKey, serverErrors, clearServerError, submit, startAgain };
}

"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { programmeForClass, visible } from "@/content/academics";
import { codeWording, messageProblem, type FormText, type FormWording } from "@/content/forms";
import { cn } from "@/lib/cn";

import { choicesFor } from "./choices";
import { FORM_PARTS, type FormField, type FormKind } from "./definitions";
import { arrange, ExtraControl, extraPayload, extraProblem } from "./extraFields";
import { Checkbox, FieldShell, FormGroup, Honeypot, RadioGroup, SelectInput, TextArea, TextInput } from "./fields";
import { AvailabilityNotice, Notice, PrivacyLinkText, SubmitButton, SuccessPanel } from "./FormStatus";
import { useFormSubmission } from "./useFormSubmission";
import { messageLength, validEmail, validMobile, validName } from "./validation";

type Values = Record<string, string>;
type Errors = Record<string, string | undefined>;

const PRIVACY = "privacy_acknowledged";
/** Choices that depend on the class. */
const isRecords = (field: FormField) => field.kind === "records";

const TEXT_INPUT = {
  name: { type: "text", inputMode: undefined, maxLength: 100 },
  mobile: { type: "tel", inputMode: "tel", maxLength: 16 },
  email: { type: "email", inputMode: "email", maxLength: 254 },
} as const;
const VALID = { name: validName, mobile: validMobile, email: validEmail };

function fieldProblem(
  field: FormField,
  value: string,
  choices: readonly { value: string }[],
  text: FormText,
): string | undefined {
  const v = text.validation;
  if (field.kind === "area") {
    const length = messageLength(value);
    const { min = 0, max = 1000 } = field;
    return length < min || length > max ? messageProblem(text, min, max) : undefined;
  }
  if (!value.trim() && !field.required) return undefined;
  if (field.kind !== "text") return choices.some((choice) => choice.value === value) ? undefined : v.select;
  const type = field.type ?? "name";
  return VALID[type](value) ? undefined : v[type];
}

/** The programme of the chosen class, shown but never sent. */
function ProgrammeOutput({ id, label, help, value }: { id: string; label: string; help?: string; value: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <p id={`${id}-label`} className="text-sm font-semibold text-navy">
        {label}
      </p>
      <output
        aria-labelledby={`${id}-label`}
        aria-describedby={help ? `${id}-help` : undefined}
        className="flex min-h-[3.125rem] items-center rounded-xl border border-dashed border-navy/20 bg-mist/60 px-4 py-3 text-base font-medium text-navy"
      >
        {value || "—"}
      </output>
      {help && (
        <p id={`${id}-help`} className="text-xs text-slate-text">
          {help}
        </p>
      )}
    </div>
  );
}

/**
 * Any of the six public forms. Read-only until the backend reports that live
 * submissions are enabled. Fields and rules: definitions.ts; words: content/forms.ts,
 * or the published CMS wording in CMS mode (lib/cms/formWording.ts); choices: choices.ts.
 */
export function PublicForm({ form, wording }: { form: FormKind; wording?: FormWording }) {
  // CMS mode: the published wording of the page (lib/cms/formWording.ts); otherwise the website's own.
  const { copy, text: common } = wording ?? codeWording(form);
  const parts = FORM_PARTS[form];
  const groups = visible(copy.groups);

  const uid = useId();
  const id = (name: string) => `${uid}-${name}`;
  const { phase, options, reference, errorKey, serverErrors, clearServerError, submit, startAgain } =
    useFormSubmission(form);
  // The published field list (Form Field Manager), sent with the choices while the forms are on.
  const layout = options?.fields?.[form];
  const entries = groups.map((group) => arrange(parts[group.id] ?? [], group.id, layout));
  const all = entries.flat();
  const fields = all.flatMap((entry) => ("core" in entry && entry.core.kind !== "derived" ? [entry.core] : []));
  const extras = all.flatMap((entry) => ("extra" in entry ? [entry.extra] : []));
  const names = [
    ...all.flatMap((entry) =>
      "extra" in entry ? [entry.extra.field] : entry.core.kind === "derived" ? [] : [entry.core.name],
    ),
    PRIVACY,
  ];
  const [values, setValues] = useState<Values>({});
  const [privacy, setPrivacy] = useState(false);
  const [honeypot, setHoneypot] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  /** The last press of the button found fields to correct. */
  const [checked, setChecked] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);
  /** The server refused: move to the problem as soon as the fields work again. */
  const showProblem = useRef(false);

  const firstServerError = names.find((name) => serverErrors[name]);
  useEffect(() => {
    if (!showProblem.current || !errorKey || phase === "submitting") return;
    showProblem.current = false;
    const field = firstServerError && document.getElementById(`${uid}-${firstServerError}`);
    (field && phase === "ready" ? field : alertRef.current)?.focus();
  }, [phase, errorKey, firstServerError, uid]);

  const value = (name: string) => values[name] ?? "";
  const choices = (field: FormField, classNumber = value("student_class")) =>
    choicesFor(field, copy, options, classNumber);
  const fieldError = (name: string) => errors[name] ?? (serverErrors[name] || undefined);

  function change(name: string, next: string) {
    const changed: Values = { [name]: next };
    const found: Errors = { [name]: undefined };
    if (name === "student_class") {
      // Keep a board, subject or course only if it also fits the new class.
      for (const field of fields.filter(isRecords)) {
        const current = value(field.name);
        if (!current || choices(field, next).some((choice) => choice.value === current)) continue;
        changed[field.name] = "";
        found[field.name] = next ? common.validation.select : undefined;
      }
    }
    setValues((current) => ({ ...current, ...changed }));
    setErrors((current) => ({ ...current, ...found }));
    Object.keys(changed).forEach(clearServerError);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (phase !== "ready") return;
    const found: Errors = {};
    for (const field of fields) found[field.name] = fieldProblem(field, value(field.name), choices(field), common);
    for (const extra of extras) found[extra.field] = extraProblem(extra, value(extra.field), common);
    if (!privacy) found[PRIVACY] = common.privacy.required;
    setErrors(found);
    const first = names.find((name) => found[name]);
    setChecked(Boolean(first));
    if (first) {
      document.getElementById(id(first))?.focus();
      return;
    }
    const payload: Record<string, unknown> = { [PRIVACY]: privacy };
    for (const field of fields) {
      payload[field.name] = field.type === "email" ? value(field.name).trim() : value(field.name);
    }
    for (const extra of extras) payload[extra.field] = extraPayload(extra, value(extra.field));
    showProblem.current = true;
    if (await submit(payload, honeypot)) {
      showProblem.current = false;
      setValues({});
      setPrivacy(false);
      setHoneypot("");
    }
  }

  if (phase === "success") {
    return (
      <SuccessPanel
        title={copy.success.title}
        text={copy.success.text}
        reference={reference}
        againLabel={copy.success.again}
        onAgain={() => {
          setErrors({});
          void startAgain();
        }}
      />
    );
  }

  const editable = phase === "ready" || phase === "submitting";
  const selectedClass = Number(value("student_class")) || null;
  const programme = selectedClass ? programmeForClass(selectedClass) : undefined;
  // The contact form has the note for students in its first line, the others in a box.
  const inLine = form === "contact";
  const gap = inLine ? "gap-5" : "gap-6";
  const problem =
    checked && Object.values(errors).some(Boolean)
      ? common.errorSummaryTitle
      : errorKey && (common.errors[errorKey] ?? common.errors.error);

  function control(field: FormField) {
    const { name, kind, required, type = "name" } = field;
    const text = copy.fields[name];
    const error = fieldError(name);
    const className = field.wide ? "sm:col-span-2" : undefined;
    if (kind === "derived") {
      return (
        <ProgrammeOutput
          key={name}
          id={id(name)}
          label={text.label}
          help={text.help}
          value={programme ? `${programme.name} (${programme.classes})` : ""}
        />
      );
    }
    const shared = {
      id: id(name),
      name,
      value: value(name),
      onChange: (next: string) => change(name, next),
      required,
      help: text.help,
      error,
    };
    if (kind === "radio") {
      return (
        <div key={name} className={className}>
          <RadioGroup
            id={shared.id}
            name={name}
            legend={text.label}
            value={shared.value}
            onChange={shared.onChange}
            options={choices(field)}
            error={error}
            requiredMark={common.requiredMark}
          />
        </div>
      );
    }
    // Board and subject open once a class is chosen; until then they ask for it.
    const needsClass = isRecords(field) && name !== "course" && editable && !selectedClass;
    const prompt =
      (needsClass && copy.fields.student_class?.placeholder) || text.placeholder || common.validation.select;
    return (
      <FieldShell
        key={name}
        id={shared.id}
        label={text.label}
        required={required}
        requiredMark={common.requiredMark}
        optionalMark={common.optionalMark}
        help={text.help}
        error={error}
        className={className}
      >
        {kind === "area" ? (
          <TextArea {...shared} maxLength={field.max} rows={required ? 5 : 4} />
        ) : kind === "text" ? (
          <TextInput
            {...shared}
            {...TEXT_INPUT[type]}
            autoComplete={field.autoComplete}
            placeholder={text.placeholder}
          />
        ) : (
          <SelectInput {...shared} options={choices(field)} placeholder={prompt} disabled={needsClass} />
        )}
      </FieldShell>
    );
  }

  return (
    <form
      ref={formRef}
      noValidate
      onSubmit={onSubmit}
      aria-describedby={copy.intro ? id("intro") : undefined}
      aria-busy={phase === "loading" || phase === "submitting" || undefined}
      className={cn("relative flex flex-col", gap)}
    >
      {copy.intro && (
        <p id={id("intro")} className="text-sm text-slate-text">
          {copy.intro} {inLine && copy.minorNote}
        </p>
      )}
      <AvailabilityNotice phase={phase} states={common.states} />
      {!inLine && copy.minorNote && <Notice tone="info">{copy.minorNote}</Notice>}
      {problem && (
        <div ref={alertRef} tabIndex={-1} className="scroll-mt-24 rounded-xl outline-none">
          <Notice tone="error" title={problem} live />
        </div>
      )}

      <fieldset disabled={phase !== "ready"} className={cn("flex min-w-0 flex-col", gap)}>
        {groups.map((group, index) => (
          <FormGroup key={group.id} step={index + 1} legend={group.legend} description={group.description}>
            <div className="grid gap-5 sm:grid-cols-2">
              {entries[index].flatMap((entry) => {
                if ("extra" in entry) {
                  const name = entry.extra.field;
                  return [
                    <ExtraControl
                      key={name}
                      extra={entry.extra}
                      id={id(name)}
                      value={value(name)}
                      onChange={(next) => change(name, next)}
                      error={fieldError(name)}
                      text={common}
                    />,
                  ];
                }
                const field = entry.core;
                return [
                control(field),
                field.kind === "derived" && programme && copy.classNotice && (
                  <Notice key="class-notice" tone="info" live className="sm:col-span-2">
                    {copy.classNotice
                      .replace("{class}", String(selectedClass))
                      .replace("{programme}", programme.name)
                      .replace("{range}", programme.classes)}
                  </Notice>
                ),
                ];
              })}
            </div>
          </FormGroup>
        ))}

        <Checkbox
          id={id(PRIVACY)}
          name={PRIVACY}
          checked={privacy}
          onChange={(next) => {
            setPrivacy(next);
            setErrors((current) => ({ ...current, [PRIVACY]: undefined }));
            clearServerError(PRIVACY);
          }}
          error={fieldError(PRIVACY)}
        >
          <PrivacyLinkText privacy={common.privacy} />
        </Checkbox>
        <Honeypot value={honeypot} onChange={setHoneypot} label={common.honeypotLabel} />
      </fieldset>

      <div
        className={cn("flex", inLine ? "justify-end" : "flex-col gap-3 sm:flex-row sm:items-center sm:justify-between")}
      >
        {copy.noGuarantee && <p className="text-sm text-slate-text">{copy.noGuarantee}</p>}
        <SubmitButton phase={phase} label={copy.submit} busyLabel={common.submitting} />
      </div>
    </form>
  );
}

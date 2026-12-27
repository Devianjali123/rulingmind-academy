import type { FormOption, FormText } from "@/content/forms";
import { messageProblem } from "@/content/forms";

import type { PublishedExtra, PublishedFields } from "./choices";
import type { FormField } from "./definitions";
import { FieldShell, SelectInput, TextArea, TextInput } from "./fields";
import { messageLength, validEmail, validMobile } from "./validation";

/**
 * The additional fields of the Form Field Manager on the public forms (FM-3).
 *
 * Only the PUBLISHED field list counts: the server sends it with the form's
 * choices (GET /api/forms/options/, only while the forms are on) and checks
 * every answer again (apps/enquiries/fields_runtime.py). A form without a
 * published field list is exactly as built in code.
 */

/** One place in a part of the form: a field built in code, or an additional one. */
export type Entry = { core: FormField } | { extra: PublishedExtra };

/** The longest answer of each text type (as apps/cms/form_fields.py). */
const LENGTH_LIMIT = { text: 200, textarea: 2000 } as const;
const NUMBER_MIN = 0;
const NUMBER_MAX = 999_999;

/**
 * The fields of one part of the form, in the published order. Without a
 * published list: the part as built in code. With one: the core fields it
 * shows (a switched-off optional field is left out) and the additional fields
 * of this part, in the list's order.
 */
export function arrange(part: readonly FormField[], group: string, layout?: PublishedFields): Entry[] {
  if (!layout) return part.map((core) => ({ core }));
  const place = new Map(layout.order.map((name, index) => [name, index]));
  const entries: { at: number; entry: Entry }[] = [
    ...part.filter((core) => place.has(core.name)).map((core) => ({ at: place.get(core.name)!, entry: { core } })),
    ...layout.extras
      .filter((extra) => extra.group === group && place.has(extra.field))
      .map((extra) => ({ at: place.get(extra.field)!, entry: { extra } })),
  ];
  return entries.sort((a, b) => a.at - b.at).map(({ entry }) => entry);
}

const longest = (extra: PublishedExtra) =>
  extra.type === "text" || extra.type === "textarea"
    ? extra.maxLength && extra.maxLength <= LENGTH_LIMIT[extra.type]
      ? extra.maxLength
      : LENGTH_LIMIT[extra.type]
    : undefined;

const numberRange = (extra: PublishedExtra) => ({
  low: extra.min ?? NUMBER_MIN,
  high: extra.max ?? NUMBER_MAX,
});

const asOptions = (extra: PublishedExtra): FormOption[] =>
  (extra.choices ?? []).map(({ value, label }, order) => ({ value, label, order, published: true }));

/** The same checks as the server, for faster feedback; the server decides. */
export function extraProblem(extra: PublishedExtra, value: string, text: FormText): string | undefined {
  const v = text.validation;
  const empty = !value.trim();
  if (extra.type === "text" || extra.type === "textarea") {
    const length = messageLength(value);
    const max = longest(extra)!;
    const min = Math.max(extra.minLength ?? 0, extra.required ? 1 : 0);
    if (empty && !extra.required) return undefined;
    return length < min || length > max ? messageProblem(text, min, max) : undefined;
  }
  if (empty) return extra.required ? (extra.type === "select" ? v.select : requiredProblem(extra, text)) : undefined;
  if (extra.type === "email") return validEmail(value) ? undefined : v.email;
  if (extra.type === "phone") return validMobile(value) ? undefined : v.mobile;
  if (extra.type === "number") {
    const { low, high } = numberRange(extra);
    const digits = value.trim();
    const number = Number(digits);
    return /^[0-9]{1,6}$/.test(digits) && number >= low && number <= high ? undefined : numberProblem(low, high);
  }
  return (extra.choices ?? []).some((choice) => choice.value === value) ? undefined : v.select;
}

function requiredProblem(extra: PublishedExtra, text: FormText): string {
  if (extra.type === "email") return text.validation.email;
  if (extra.type === "phone") return text.validation.mobile;
  const { low, high } = numberRange(extra);
  return numberProblem(low, high);
}

/** As the server's message (apps/enquiries/fields_runtime.py). */
const numberProblem = (low: number, high: number) =>
  `Enter a number from ${low.toLocaleString("en-US")} to ${high.toLocaleString("en-US")}.`;

/** What is sent for the answer (the server cleans it again). */
export const extraPayload = (extra: PublishedExtra, value: string) =>
  extra.type === "email" || extra.type === "number" ? value.trim() : value;

type ControlProps = {
  extra: PublishedExtra;
  id: string;
  value: string;
  onChange: (next: string) => void;
  error?: string;
  text: FormText;
};

/** An additional field: its own published label, help and example; a fixed type. */
export function ExtraControl({ extra, id, value, onChange, error, text }: ControlProps) {
  const { field: name, type, required } = extra;
  const help = extra.help || undefined;
  const placeholder = extra.placeholder || undefined;
  const shared = { id, name, value, onChange, required, help, error };
  return (
    <FieldShell
      id={id}
      label={extra.label}
      required={required}
      requiredMark={text.requiredMark}
      optionalMark={text.optionalMark}
      help={help}
      error={error}
      className={type === "textarea" ? "sm:col-span-2" : undefined}
    >
      {type === "textarea" ? (
        <TextArea {...shared} maxLength={longest(extra)} rows={required ? 5 : 4} />
      ) : type === "select" ? (
        <SelectInput {...shared} options={asOptions(extra)} placeholder={placeholder ?? text.validation.select} />
      ) : type === "email" ? (
        <TextInput {...shared} type="email" inputMode="email" autoComplete="off" maxLength={254} placeholder={placeholder} />
      ) : type === "phone" ? (
        <TextInput {...shared} type="tel" inputMode="tel" autoComplete="off" maxLength={16} placeholder={placeholder} />
      ) : type === "number" ? (
        <TextInput {...shared} inputMode="numeric" autoComplete="off" maxLength={6} placeholder={placeholder} />
      ) : (
        <TextInput {...shared} autoComplete="off" maxLength={longest(extra)} placeholder={placeholder} />
      )}
    </FieldShell>
  );
}

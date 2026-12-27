"use client";

import { useId, useState } from "react";

import { ActionButton } from "@/components/admin/editor/EntryActions";
import { AdminButton, SelectField } from "@/components/admin/ui";
import { DAYS, type AcademicRow, type ClassTime } from "@/lib/admin/academics";
import { cn } from "@/lib/cn";

type Shared = { label: string; help?: string; error?: string; value: string; onChange: (value: string) => void };

const box = "flex min-w-0 flex-col gap-3 rounded-xl border p-4 md:col-span-2";

function Frame({ label, help, error, children }: Omit<Shared, "value" | "onChange"> & { children: React.ReactNode }) {
  const id = useId();
  return (
    <fieldset className={cn(box, error ? "border-red-700" : "border-line")} aria-describedby={error || help ? id : undefined}>
      <legend className="px-1 text-sm font-semibold text-navy">{label}</legend>
      {(error || help) && (
        <p id={id} className={cn("text-sm", error ? "font-medium text-red-800" : "text-slate-text")}>
          {error ?? help}
        </p>
      )}
      {children}
    </fieldset>
  );
}

/** Several subjects of one class. The value is a list of ids: "4,7". */
export function SubjectsField({ offerings, classes, ...shared }: Shared & { offerings: AcademicRow[]; classes: AcademicRow[] }) {
  const { value, onChange } = shared;
  const [first] = useState(value);
  const ids = value ? value.split(",").map(Number) : [];
  const classOf = (list: string) => offerings.find((row) => list.split(",").includes(String(row.id)))?.classLevelId;
  const [level, setLevel] = useState(String(classOf(value) ?? ""));
  const chosenClass = classes.find((row) => String(row.id) === level);
  const usable = offerings.filter((row) => row.status !== "not_offered" || first.split(",").includes(String(row.id)));
  const shown = usable.filter((row) => String(row.classLevelId) === level);
  const toggle = (id: number) =>
    onChange(
      (ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id])
        .toSorted((a, b) => a - b)
        .join(","),
    );
  return (
    <Frame {...shared}>
      <SelectField
        label="Class"
        value={level}
        onChange={(next) => {
          setLevel(next);
          onChange(next && next === String(classOf(first) ?? "") ? first : "");
        }}
        options={[
          { value: "", label: usable.length ? "Choose a class" : "No class offers anything yet" },
          ...classes
            .filter((row) => usable.some((item) => item.classLevelId === row.id))
            .map((row) => ({ value: String(row.id), label: row.label })),
        ]}
      />
      {shown.length > 0 && (
        <ul className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {shown.map((row) => (
            <li key={row.id}>
              <label className="flex min-h-11 items-center gap-3 text-sm text-navy">
                <input type="checkbox" checked={ids.includes(row.id)} onChange={() => toggle(row.id)} className="size-5 shrink-0 accent-navy" />
                {/* "Class 7 · Board · Subject": the class is chosen above. */}
                <span className="min-w-0 break-words">{row.label.replace(`${chosenClass?.label} · `, "")}</span>
              </label>
            </li>
          ))}
        </ul>
      )}
    </Frame>
  );
}

const timeClass =
  "block min-h-11 w-full rounded-lg border border-line bg-white px-3 text-sm text-navy focus-visible:border-blue-bright " +
  "focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none";

/** Days and times of a batch. The value is the list as JSON text. */
export function TimetableField(shared: Shared) {
  const times = JSON.parse(shared.value) as ClassTime[];
  const set = (next: ClassTime[]) => shared.onChange(JSON.stringify(next));
  const change = (index: number, part: Partial<ClassTime>) =>
    set(times.map((time, place) => (place === index ? { ...time, ...part } : time)));
  return (
    <Frame {...shared}>
      {times.length === 0 && <p className="text-sm text-slate-text">Not entered yet</p>}
      <ul className="flex flex-col gap-3">
        {times.map((time, index) => {
          const of = `line ${index + 1}`;
          return (
            <li key={index} className="grid items-end gap-3 sm:grid-cols-[1.4fr_1fr_1fr_auto]">
              <label className="text-sm font-medium text-navy">
                Day<span className="sr-only"> of {of}</span>
                <select value={time.day} onChange={(event) => change(index, { day: event.target.value })} className={timeClass}>
                  {DAYS.map((day) => (
                    <option key={day.value} value={day.value}>
                      {day.label}
                    </option>
                  ))}
                </select>
              </label>
              {(["startsAt", "endsAt"] as const).map((part) => (
                <label key={part} className="text-sm font-medium text-navy">
                  {part === "startsAt" ? "From" : "Until"}
                  <span className="sr-only"> of {of}</span>
                  <input
                    type="time"
                    value={time[part] ?? ""}
                    onChange={(event) => change(index, { [part]: event.target.value || null })}
                    className={timeClass}
                  />
                </label>
              ))}
              <ActionButton icon="delete" label="Remove" of={of} danger onClick={() => set(times.filter((_, place) => place !== index))} />
            </li>
          );
        })}
      </ul>
      <AdminButton
        tone="outline"
        className="min-h-10 self-start py-1.5"
        onClick={() => {
          const free = DAYS.find((day) => !times.some((time) => time.day === day.value)) ?? DAYS[0];
          set([...times, { day: free.value, startsAt: null, endsAt: null }]);
        }}
      >
        Add a day
      </AdminButton>
    </Frame>
  );
}

/** An explicit confirmation before a step that is hard to take back. */
export function Understood({ checked, onChange, children }: { checked: boolean; onChange: (on: boolean) => void; children: string }) {
  return (
    <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-gold/60 bg-gold/[0.07] p-3.5 text-navy">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-0.5 size-5 shrink-0 accent-navy"
      />
      <span>{children}</span>
    </label>
  );
}

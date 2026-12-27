import { BoardMotif, type BoardMotifName } from "@/components/illustrations/BoardMotif";
import { Icon } from "@/components/illustrations/Icons";
import { boardStyles } from "@/components/site/cards/BoardCard";
import { cn } from "@/lib/cn";

/**
 * Hero visual for a board page: glass panel with the board's abstract motif,
 * icon and "Class 10" marker. NOT an official emblem or logo. Decorative.
 */
export function BoardHeroVisual({ motif, name, className }: { motif: BoardMotifName; name: string; className?: string }) {
  const style = boardStyles[motif];
  return (
    <div aria-hidden="true" data-placeholder="true" className={cn("relative mx-auto w-full max-w-sm", className)}>
      <div className="absolute -inset-4 -z-10 rounded-[2.25rem] bg-gold/20 blur-2xl" />
      <div className="relative overflow-hidden rounded-panel bg-white p-6 shadow-floating">
        <span className={cn("absolute inset-x-0 top-0 h-1.5 bg-linear-to-r", style.accent)} />
        <div className="bg-grid-light absolute inset-0" />
        <BoardMotif motif={motif} className="relative mx-auto w-full max-w-[15rem]" />
        <div className="relative mt-2 flex items-center gap-3">
          <span className={cn("grid size-11 place-items-center rounded-xl bg-linear-to-br shadow-raised", style.accent, style.iconText)}>
            <Icon name={style.icon} className="size-6" />
          </span>
          <div className="leading-tight">
            <p className="font-display text-xl font-semibold text-navy">{name}</p>
            <p className="text-sm text-slate-text">Class 10</p>
          </div>
          <span className="ml-auto rounded-full bg-gold px-3 py-1 font-display text-lg font-bold text-navy shadow-raised">10</span>
        </div>
      </div>
    </div>
  );
}

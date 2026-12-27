import type { ReactNode } from "react";

import { Reveal } from "@/components/motion/Reveal";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { cn } from "@/lib/cn";

type SectionHeadingProps = {
  id: string;
  eyebrow: string;
  heading: string;
  children?: ReactNode;
  tone?: "light" | "dark";
  align?: "left" | "center";
};

/** Eyebrow + h2 (+ optional intro) at the top of a section; the eyebrow line draws in on reveal. */
export function SectionHeading({
  id,
  eyebrow,
  heading,
  children,
  tone = "light",
  align = "left",
}: SectionHeadingProps) {
  return (
    <Reveal className={cn("max-w-2xl", align === "center" && "mx-auto text-center")}>
      <Eyebrow
        className={cn(
          "eyebrow-line",
          tone === "dark" ? "text-gold-light" : "text-slate-text",
          align === "center" && "justify-center",
        )}
      >
        {eyebrow}
      </Eyebrow>
      <h2 id={id} className="mt-2 text-[1.625rem] leading-[1.15] font-semibold sm:text-[2rem] lg:text-[2.375rem]">
        {heading}
      </h2>
      {children}
    </Reveal>
  );
}

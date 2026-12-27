import Link from "next/link";
import type { ComponentPropsWithoutRef, ReactNode } from "react";

import { cn } from "@/lib/cn";

type Variant = "primary" | "secondary" | "outline-light" | "ghost";
type Size = "md" | "lg";

const base =
  "group relative inline-flex min-h-11 items-center justify-center gap-2 rounded-full font-semibold " +
  "transition-[transform,background-color,color,border-color] duration-[var(--motion-base)] ease-[var(--ease-premium)] " +
  "active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50";

const variants: Record<Variant, string> = {
  // Navy text on gold: contrast 5.7:1 (WCAG AA). Gold glow fades in on hover.
  primary:
    "btn-shine bg-gold text-navy hover:-translate-y-0.5 hover:bg-gold-light " +
    "before:pointer-events-none before:absolute before:inset-0 before:rounded-full before:shadow-glow-gold " +
    "before:opacity-0 before:transition-opacity before:duration-[var(--motion-base)] hover:before:opacity-100",
  secondary: "bg-navy text-white shadow-soft hover:-translate-y-0.5 hover:bg-blue-deep",
  "outline-light":
    "border border-white/40 text-white hover:-translate-y-0.5 hover:border-gold-light hover:text-gold-light",
  ghost: "text-navy hover:bg-navy/5",
};

const sizes: Record<Size, string> = {
  md: "px-5 py-2.5 text-sm",
  lg: "px-7 py-3.5 text-base",
};

type StyleProps = {
  variant?: Variant;
  size?: Size;
  className?: string;
  children: ReactNode;
};

type LinkProps = StyleProps & { href: string } & Omit<
    ComponentPropsWithoutRef<typeof Link>,
    keyof StyleProps | "href"
  >;
type NativeButtonProps = StyleProps & { href?: never } & Omit<
    ComponentPropsWithoutRef<"button">,
    keyof StyleProps
  >;

export function buttonClasses(variant: Variant = "primary", size: Size = "md", className?: string) {
  return cn(base, variants[variant], sizes[size], className);
}

/** Brand button. Renders a Next.js <Link> when `href` is given, otherwise a <button>. */
export function Button({ variant, size, className, children, ...rest }: LinkProps | NativeButtonProps) {
  const classes = buttonClasses(variant, size, className);
  const content = <span className="relative inline-flex items-center gap-2">{children}</span>;

  if (typeof rest.href === "string") {
    const linkProps = rest as Omit<LinkProps, keyof StyleProps>;
    return (
      <Link className={classes} {...linkProps}>
        {content}
      </Link>
    );
  }

  const { type = "button", ...buttonProps } = rest as Omit<NativeButtonProps, keyof StyleProps>;
  return (
    <button type={type} className={classes} {...buttonProps}>
      {content}
    </button>
  );
}

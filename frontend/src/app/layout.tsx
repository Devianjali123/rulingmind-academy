import type { Metadata, Viewport } from "next";
import { Fraunces, Plus_Jakarta_Sans } from "next/font/google";

import { SkipLink } from "@/components/ui/SkipLink";
import { MOTION_MODE_SCRIPT } from "@/lib/motion-mode";
import { site } from "@/lib/site";

import "./globals.css";

// Self-hosted at build time by next/font: no requests to Google from visitors.
const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-jakarta",
});

const fraunces = Fraunces({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-fraunces",
});

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: {
    default: site.name,
    template: `%s | ${site.name}`,
  },
  description: `${site.name}: ${site.tagline}`,
  applicationName: site.name,
  // Not indexed by search engines until the website is approved for launch.
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  themeColor: "#10264D",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-IN" className={`${jakarta.variable} ${fraunces.variable}`} suppressHydrationWarning>
      <head>
        {/* Sets data-js / data-motion before first paint (see lib/motion-mode.ts). */}
        <script dangerouslySetInnerHTML={{ __html: MOTION_MODE_SCRIPT }} />
      </head>
      <body className="min-h-dvh">
        <SkipLink />
        {children}
      </body>
    </html>
  );
}

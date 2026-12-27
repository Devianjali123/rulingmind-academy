/**
 * Exports the present header, footer and site-wide values for the CMS.
 *
 *   node tools/content-export/site-areas.mjs
 *
 * Reads frontend/src and writes ONE file:
 *   backend/apps/cms/import_data/site-areas.json
 * It has no database access, makes no network request and reads no .env file.
 *
 * Contact details are never exported: they stay empty until they are approved.
 */
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { installLoader } from "./loader.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const frontend = path.join(root, "frontend");
const output = path.join(root, "backend/apps/cms/import_data/site-areas.json");
const SOURCES = [
  "app/layout.tsx",
  "components/site/FooterLink.tsx",
  "components/site/MobileMenu.tsx",
  "components/site/NavLinks.tsx",
  "components/site/SiteFooter.tsx",
  "components/site/SiteHeader.tsx",
  "components/site/Wordmark.tsx",
  "content/academics.ts",
  "content/navigation.ts",
  "lib/site.ts",
];
const read = (name) => readFileSync(path.join(frontend, "src", name), "utf8");

const load = installLoader(frontend);
const { footer, isNavGroup, mainNavigation, studentLogin } = await load("content/navigation.ts");
const { site } = await load("lib/site.ts");

// --- what visitors see today --------------------------------------------------
const require = createRequire(path.join(frontend, "package.json"));
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const ENTITIES = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#x27;": "'" };
const decode = (text) => text.replace(/&(amp|lt|gt|quot|#x27);/g, (entity) => ENTITIES[entity]);

/** Every piece of text, and every link with its own pieces of text, in order. */
async function shown(file, name) {
  const html = renderToStaticMarkup(React.createElement((await load(`components/site/${file}.tsx`))[name]));
  const texts = [];
  const links = [];
  let open = null;
  for (const [, tag, text] of html.matchAll(/(<[^>]*>)|([^<]+)/g)) {
    if (tag) {
      if (/^<a[\s>]/.test(tag)) links.push((open = { href: decode(tag.match(/href="([^"]*)"/)[1]), texts: [] }));
      if (tag === "</a>") open = null;
    } else if (text.trim()) {
      texts.push(decode(text).trim());
      open?.texts.push(decode(text).trim());
    }
  }
  return { texts, links };
}
const rendered = { header: await shown("SiteHeader", "SiteHeader"), footer: await shown("SiteFooter", "SiteFooter") };

// The title ending and the description stand in the root layout, which cannot be loaded without Next.js.
const fill = (text) => text.replaceAll("${site.name}", site.name).replaceAll("${site.tagline}", site.tagline);
function fromLayout(pattern, what) {
  const found = read("app/layout.tsx").match(pattern)?.[1];
  if (!found || fill(found).includes("$")) throw new Error(`The ${what} in app/layout.tsx was not recognised.`);
  return fill(found);
}
const titleEnding = fromLayout(/template: `%s ([^`]+)`/, "title ending");
const description = fromLayout(/\n {2}description: `([^`]+)`/, "description");

// --- the areas ------------------------------------------------------------------
const slug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const inOrder = (list) => [...list].sort((a, b) => a.order - b.order);
const link = (item) => ({ id: slug(item.label), visible: item.published ?? true, label: item.label, href: item.href, newTab: false });
const links = (list) => inOrder(list).map(link);

const portalLink = rendered.footer.links.find((item) => item.href === studentLogin.href);
if (portalLink?.texts.length !== 1) throw new Error("The Student Login link of the footer was not found.");

const areas = {
  header: {
    menu: {
      items: inOrder(mainNavigation).map((item) =>
        isNavGroup(item)
          ? {
              id: slug(item.label),
              visible: item.published,
              label: item.label,
              href: "",
              newTab: false,
              links: inOrder(item.children).map((child) => ({ ...link(child), description: child.description ?? "" })),
            }
          : { ...link(item), links: [] },
      ),
    },
  },
  footer: {
    // The sentence of the present footer belongs to "legal" and waits there for approval.
    about: { description: "" },
    columns: {
      columns: inOrder(footer.columns).map((column) => ({
        id: slug(column.heading),
        visible: true,
        heading: column.heading,
        links: links(column.links),
      })),
    },
    portal: { linkText: portalLink.texts[0] },
    bottom: { copyright: footer.copyright, legalLinks: links(footer.legal) },
  },
  details: {
    names: { siteName: site.name, tagline: site.tagline },
    logos: { onDark: {}, onLight: {}, icon: {} },
    portal: { label: studentLogin.label, address: studentLogin.href },
  },
  search: { defaults: { titleEnding, description, shareImage: {} }, exceptions: { pages: [] } },
  legal: {
    // Left empty until the owner confirms the wording; see "withheld" below.
    statements: { position: "", boardNote: "" },
    privacyContact: { name: "", email: "", address: "", confirmed: false },
    pages: {
      privacyPolicy: footer.legal.find((item) => item.label === "Privacy Policy").href,
      terms: footer.legal.find((item) => item.label === "Terms").href,
    },
  },
};

// Shown on the website today, but deliberately not copied.
const withheld = { "legal.statements.position": footer.description };

const sources = Object.fromEntries(
  SOURCES.map((name) => [`frontend/src/${name}`, createHash("sha256").update(readFileSync(path.join(frontend, "src", name))).digest("hex")]),
);
mkdirSync(path.dirname(output), { recursive: true });
writeFileSync(output, `${JSON.stringify({ format: 1, areas, withheld, rendered, sources }, null, 1)}\n`);
console.log(`Exported ${Object.keys(areas).length} areas to ${path.relative(root, output).replaceAll("\\", "/")}`);

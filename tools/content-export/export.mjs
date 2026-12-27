/**
 * Exports the current website content for the CMS import.
 *
 *   node tools/content-export/export.mjs
 *
 * Reads frontend/src and writes ONE file:
 *   backend/apps/cms/import_data/website-content.json
 * It has no database access, makes no network request and reads no .env file.
 *
 * The file holds the 23 imported pages as CMS documents, the wording of the
 * four newer forms (made by prepare_form_pages, not by the import), the shared academic records,
 * what each real page shows when rendered (to compare against), and a
 * fingerprint of every website source file (to detect an out-of-date export).
 */
import { createHash } from "node:crypto";
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { buildDocuments } from "./documents.mjs";
import { installLoader } from "./loader.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const frontend = path.join(root, "frontend");
const src = path.join(frontend, "src");
const output = path.join(root, "backend/apps/cms/import_data/website-content.json");

const load = installLoader(frontend);
const { records, pages, newForms, source } = await buildDocuments(load);

// --- what the real pages show -----------------------------------------------
const require = createRequire(path.join(frontend, "package.json"));
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");

const ENTITIES = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#x27;": "'" };
const normal = (text) => text.replace(/\s+/g, " ").trim();
const decode = (text) => normal(text.replace(/&(amp|lt|gt|quot|#x27);/g, (entity) => ENTITIES[entity]));
const VOID = new Set(["area", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"]);

/** Lists what a rendered page contains. React's output is well-formed. */
function inspect(html) {
  const found = {
    texts: [], // visible text, in reading order
    artwork: [], // text inside decorative artwork (hidden from screen readers)
    aria: [],
    placeholders: [],
    links: [],
    buttons: [],
    headings: [],
    icons: [],
    illustrations: [],
    images: 0,
  };
  const stack = [];
  for (const [token, tag, text] of html.matchAll(/(<[^>]*>)|([^<]+)/g)) {
    if (text !== undefined) {
      for (const open of stack) if (open.collect !== undefined) open.collect += text;
      const value = decode(text);
      if (value) found[stack.some((open) => open.hidden) ? "artwork" : "texts"].push(value);
      continue;
    }
    const name = tag.match(/^<\/?([a-zA-Z0-9]+)/)?.[1];
    if (!name) continue;
    if (tag.startsWith("</")) {
      const open = stack.pop();
      if (open?.name !== name) throw new Error(`Unexpected ${token}`);
      const value = decode(open.collect ?? "");
      if (name === "h1" || name === "h2") found.headings.push(value);
      if (name === "a") found.links.push({ href: open.href, text: value });
      if (name === "button") found.buttons.push(value);
      continue;
    }
    const attributes = Object.fromEntries(
      [...tag.matchAll(/([a-zA-Z-]+)="([^"]*)"/g)].map((match) => [match[1], decode(match[2])]),
    );
    if (attributes["aria-label"]) found.aria.push(attributes["aria-label"]);
    if (attributes.placeholder) found.placeholders.push(attributes.placeholder);
    if (attributes["data-icon"]) found.icons.push(attributes["data-icon"]);
    const illustration = attributes.class?.match(/cms-illustration-([a-z]+)/)?.[1];
    if (illustration) found.illustrations.push(illustration);
    if (name === "img") found.images += 1;
    if (!VOID.has(name) && !tag.endsWith("/>"))
      stack.push({
        name,
        href: attributes.href,
        hidden: name === "svg" || attributes["aria-hidden"] === "true",
        collect: ["a", "button", "h1", "h2"].includes(name) ? "" : undefined,
      });
  }
  return found;
}

const files = (folder) =>
  readdirSync(folder, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? files(path.join(folder, entry.name)) : [path.join(folder, entry.name)],
  );
const relative = (file) => path.relative(root, file).replaceAll("\\", "/");

const site = path.join(src, "app/(site)");
const routes = files(site)
  .filter((file) => path.basename(file) === "page.tsx")
  .map((file) => `/${path.relative(site, path.dirname(file)).replaceAll("\\", "/")}`)
  .filter((route) => !(route in newForms))
  .filter((route) => !route.includes("[")) // the CMS custom-pages route (Phase 2D) is not a website page
  .sort();
const rendered = {};
for (const route of routes) {
  const page = await load(path.join("app/(site)", route, "page.tsx"));
  // Since Phase 2D a page gives its metadata through generateMetadata; with the
  // CMS switch off (forced in loader.mjs) that is the page's own metadata.
  const { title, description } = page.metadata ?? (await page.generateMetadata());
  rendered[route] = {
    title: title.absolute ?? title,
    description,
    ...inspect(renderToStaticMarkup(React.createElement(page.default))),
  };
}

// --- texts in the content files that no document contains --------------------
const every = (value, visit, at = "", key = "") => {
  if (typeof value === "string") visit(normal(value), at, key);
  else if (value && typeof value === "object")
    for (const [name, item] of Object.entries(value)) every(item, visit, at ? `${at}.${name}` : name, name);
};
const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const carried = new Set();
every([records, pages], (text) => carried.add(text));
const carriedList = [...carried];
const shown = new Set(Object.values(rendered).flatMap((page) => [...page.texts, ...page.aria, ...page.artwork]));
const NAMES = new Set(["id", "key", "status", "subject", "symbol", "motif"]); // identifiers, not wording
const leftover = [];
every(source, (text, at, key) => {
  if (!text || NAMES.has(key)) return;
  if (carried.has(text)) return;
  if (text.includes("{")) {
    const template = new RegExp(`^${text.split(/\{\w+\}/).map(escape).join(".+")}$`);
    if (carriedList.some((item) => template.test(item))) return;
  }
  const word = new RegExp(`(^|\\W)${escape(text)}(\\W|$)`);
  const partOfLonger = carriedList.some((item) => word.test(item));
  leftover.push({ at, text, why: shown.has(text) ? "missing" : partOfLonger ? "part-of-longer-text" : "not-shown-today" });
});

// Admin Console and page preview files hold no website text. Keep in step with importer.py.
const NOT_WEBSITE_CONTENT = ["/admin/", "frontend/src/components/cms/", "frontend/src/lib/cms/", "frontend/src/proxy.ts", "frontend/src/lib/security-headers.ts", "frontend/src/lib/cache-policy.ts"];
const sources = Object.fromEntries(
  files(src)
    .map((file) => [relative(file), file])
    .filter(([name]) => !NOT_WEBSITE_CONTENT.some((part) => name.includes(part)))
    .sort((a, b) => (a[0] < b[0] ? -1 : 1))
    .map(([name, file]) => [name, createHash("sha256").update(readFileSync(file)).digest("hex")]),
);

mkdirSync(path.dirname(output), { recursive: true });
const data = { format: 1, records, pages, newForms, rendered, leftover, sources };
writeFileSync(output, `${JSON.stringify(data, null, 1)}\n`);
console.log(`Exported ${pages.length} pages (${routes.length} website routes) to ${relative(output)}`);

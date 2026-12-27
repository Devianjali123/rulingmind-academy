/**
 * Lets Node load the website's own TypeScript files in memory, read-only.
 * Nothing is compiled to disk, no server is started and no website file is
 * changed. Two components get an extra label IN MEMORY ONLY, so the rendered
 * pages say which icon and which illustration they used.
 */
import { createRequire, registerHooks } from "node:module";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const LABELS = {
  "components/illustrations/Icons.tsx": ['aria-hidden="true"', 'aria-hidden="true" data-icon={name}'],
  "components/illustrations/registry.tsx": ['cn("mx-auto', 'cn("cms-illustration-" + image.illustration, "mx-auto'],
};

export function installLoader(frontend) {
  process.env.NODE_ENV = "production";
  delete process.env.ACADEMY_PUBLIC_CMS; // export the website's own pages: CMS switch always off (Phase 2D)
  const src = path.join(frontend, "src");
  const require = createRequire(path.join(frontend, "package.json"));
  const ts = require("typescript");
  const react = JSON.stringify(pathToFileURL(require.resolve("react")).href);
  const stubs = {
    "next/link": `import React from ${react}; export default ({ href, prefetch, children, ...p }) => React.createElement("a", { href, ...p }, children);`,
    "next/navigation": `export const usePathname = () => "/"; export const useRouter = () => ({}); export const notFound = () => { throw new Error("notFound"); };`,
    // Phase 2D: imported by the CMS code the pages now reference; never used with the switch off.
    "server-only": `export {};`,
    "next/server": `export const connection = async () => {};`,
  };
  const find = (base) =>
    [base, `${base}.ts`, `${base}.tsx`, path.join(base, "index.ts"), path.join(base, "index.tsx")].find(
      (file) => /\.tsx?$/.test(file) && existsSync(file),
    );

  registerHooks({
    resolve(name, context, next) {
      if (stubs[name]) return { url: `stub:${name}`, format: "module", shortCircuit: true };
      const parent = context.parentURL ?? "";
      let base = null;
      if (name.startsWith("@/")) base = path.join(src, name.slice(2));
      else if (name.startsWith(".") && parent.startsWith("file:") && !parent.includes("node_modules"))
        base = path.join(path.dirname(fileURLToPath(parent)), name);
      const file = base && find(base);
      if (file) return { url: pathToFileURL(file).href, format: "module", shortCircuit: true };
      if (/^react(-dom)?(\/|$)/.test(name))
        return { url: pathToFileURL(require.resolve(name)).href, format: "commonjs", shortCircuit: true };
      return next(name, context);
    },
    load(url, context, next) {
      if (url.startsWith("stub:")) return { format: "module", source: stubs[url.slice(5)], shortCircuit: true };
      if (!/\.tsx?$/.test(url) || url.includes("node_modules")) return next(url, context);
      const file = fileURLToPath(url);
      let source = readFileSync(file, "utf8");
      const label = LABELS[path.relative(src, file).replaceAll("\\", "/")];
      if (label) {
        if (source.split(label[0]).length !== 2) throw new Error(`Cannot label ${file}; update loader.mjs.`);
        source = source.replace(label[0], label[1]);
      }
      const { outputText } = ts.transpileModule(source, { compilerOptions: { module: 99, target: 99, jsx: 4 } });
      return { format: "module", source: outputText, shortCircuit: true };
    },
  });
  return (relative) => import(pathToFileURL(path.join(src, relative)).href);
}

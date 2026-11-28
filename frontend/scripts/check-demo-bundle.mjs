#!/usr/bin/env node
/**
 * Fails when the demo build's browser-facing output names the real company.
 * Scans .next/static, the prerendered HTML/RSC payloads and public/.
 * Pass --skip-public for a local build, where public/ is not stripped.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FORBIDDEN = /\bartin|azma|آرتین|آزما(?![؀-ۿ])/i;
const TEXT = /\.(js|mjs|css|html|rsc|json|txt|svg|map|webmanifest|xml)$/i;

// Same rule as next.config.ts: Vercel builds into .next, a local demo build into .next-demo.
const dist = path.join(root, process.env.VERCEL === "1" ? ".next" : ".next-demo");
if (!existsSync(path.join(dist, "BUILD_ID"))) {
  console.error(`check-demo-bundle: no finished build in ${path.relative(root, dist)}; run the demo build first.`);
  process.exit(1);
}
const roots = [path.join(dist, "static"), path.join(dist, "server", "app")];
if (!process.argv.includes("--skip-public")) roots.push(path.join(root, "public"));

const hits = [];
function walk(dir) {
  if (!existsSync(dir)) return;
  for (const entry of readdirSync(dir)) {
    const full = path.join(dir, entry);
    const rel = path.relative(root, full);
    if (FORBIDDEN.test(entry)) hits.push(`${rel} (file name)`);
    if (statSync(full).isDirectory()) {
      walk(full);
      continue;
    }
    // Server-side JS keeps build paths; only the HTML/RSC it sends is checked there.
    if (full.includes(`${path.sep}server${path.sep}`) && !/\.(html|rsc|body|meta)$/i.test(entry)) continue;
    if (!TEXT.test(entry) && !/\.(body|meta)$/i.test(entry)) continue;
    const match = readFileSync(full, "utf8").match(FORBIDDEN);
    if (match) {
      const at = match.index ?? 0;
      const text = readFileSync(full, "utf8");
      hits.push(`${rel}: …${text.slice(Math.max(0, at - 40), at + 40).replace(/\s+/g, " ")}…`);
    }
  }
}
roots.forEach(walk);

if (hits.length) {
  console.error(`check-demo-bundle: ${hits.length} forbidden name(s) in the demo output:`);
  hits.slice(0, 50).forEach((h) => console.error(`  ${h}`));
  process.exit(1);
}
console.log("check-demo-bundle: demo output is free of real company names.");

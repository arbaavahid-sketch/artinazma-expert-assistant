#!/usr/bin/env node
/**
 * Prepares a fresh checkout for the public demo build (see DEMO.md).
 *
 * Next.js serves everything in public/ as-is, whatever the build mode, so the
 * demo build removes every public file except the font and the demo icon,
 * plus the app's own favicon. It deletes files, so it only runs on Vercel
 * (VERCEL=1) or with --force, and only when NEXT_PUBLIC_DEMO_MODE=1.
 */
import { existsSync, readdirSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const force = process.argv.includes("--force");

if (process.env.NEXT_PUBLIC_DEMO_MODE !== "1") {
  console.error("prepare-demo: NEXT_PUBLIC_DEMO_MODE=1 is not set; refusing to strip files.");
  process.exit(1);
}
if (process.env.VERCEL !== "1" && !force) {
  console.error("prepare-demo: deletes files from public/; runs only on Vercel or with --force.");
  process.exit(1);
}

const keep = new Set(["fonts", "demo"]);
const publicDir = path.join(root, "public");
for (const entry of readdirSync(publicDir)) {
  if (keep.has(entry)) continue;
  rmSync(path.join(publicDir, entry), { recursive: true, force: true });
  console.log(`prepare-demo: removed public/${entry}`);
}

for (const file of ["src/app/favicon.ico"]) {
  const target = path.join(root, file);
  if (existsSync(target)) {
    rmSync(target);
    console.log(`prepare-demo: removed ${file}`);
  }
}

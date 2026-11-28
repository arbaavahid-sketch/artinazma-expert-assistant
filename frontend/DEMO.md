# Public demo (`demo-assistant.sanjehtech.ir`)

A frontend-only build of the assistant for the marketing site. It has **no
backend, database or AI API**: the chat answers five pre-written sample
questions (Persian and English) and gives every other question a polite
"this is a demo" reply. Nothing is sent over the network.

## How it works

- `NEXT_PUBLIC_DEMO_MODE=1` switches `next.config.ts` to
  `pageExtensions: ["demo.tsx", "demo.ts"]`. Only `src/app/layout.demo.tsx`,
  `page.demo.tsx`, `assistant/page.demo.tsx` and `not-found.demo.tsx` are
  compiled; every real page, API route and `proxy.ts` is left out of the build
  (they return 404). The CSP limits `connect-src` to `'self'`.
- Demo code lives in `src/demo/` (scripted answers in `responder.ts`) and
  imports nothing from the real app. Brand: «دستیار هوشمند شرکت نمونه» /
  "Sample Co. assistant". A banner on every screen links to
  https://sanjehtech.ir/work/ai-assistant/.
- Without the flag the real app builds exactly as before; the `*.demo.tsx`
  files are ignored.
- `npm run build:demo` runs `scripts/prepare-demo.mjs` (deletes everything in
  `public/` except `fonts/` and `demo/`, plus `src/app/favicon.ico`; it only
  runs on Vercel or with `--force`), then `next build`, then
  `scripts/check-demo-bundle.mjs`, which fails the build if the real company
  name appears in the browser-facing output.

Run locally: `NEXT_PUBLIC_DEMO_MODE=1 npm run dev -- --port 3100` (PowerShell:
`$env:NEXT_PUBLIC_DEMO_MODE="1"; npm run dev -- --port 3100`). Off Vercel the
demo builds into `.next-demo/`, so it never overwrites the real app's `.next/`.
Local production check: `next build` with the flag set, then
`node scripts/check-demo-bundle.mjs --skip-public`.
Tests: `npx vitest run src/demo`.

## Vercel project (separate from the real app's project)

| Setting | Value |
| --- | --- |
| Project name | `sanjeh-demo-assistant` (any name) |
| Git repository / branch | this repository, production branch `demo-mode` |
| Root Directory | `frontend` |
| Framework preset | Next.js |
| Build Command | `npm run build:demo` |
| Install Command | default (`npm install`) |
| Output Directory | default |
| Environment variable | `NEXT_PUBLIC_DEMO_MODE` = `1` (Production and Preview) |

Set **no other environment variables**: no API URL, keys or tokens. Under
Domains, add `demo-assistant.sanjehtech.ir`.

## DNS (DirectAdmin → DNS Management for `sanjehtech.ir`)

Add the record Vercel shows after you add the domain:

| Name | Type | Value |
| --- | --- | --- |
| `demo-assistant` | `CNAME` | the value Vercel shows (usually `cname.vercel-dns.com.` or a project-specific `….vercel-dns-0xx.com.`) |

Keep the trailing dot if DirectAdmin requires a full name. Vercel issues the
HTTPS certificate once the record resolves.

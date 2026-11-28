import type { NextConfig } from "next";

// Public demo build (see DEMO.md). Only *.demo.tsx route files are compiled, so
// no real page, API route or proxy is part of the bundle, and the browser may
// connect to nothing but this origin.
const isDemo = process.env.NEXT_PUBLIC_DEMO_MODE === "1";

const nextConfig: NextConfig = {
  ...(isDemo ? { pageExtensions: ["demo.tsx", "demo.ts"] } : {}),
  // Locally the demo builds beside the real app's .next/ instead of over it.
  ...(isDemo && process.env.VERCEL !== "1" ? { distDir: ".next-demo" } : {}),
  // Type-check only the demo files, not the real app the demo build leaves out.
  ...(isDemo ? { typescript: { tsconfigPath: "tsconfig.demo.json" } } : {}),

  // Enable standalone output for optimised Docker production images
  output: "standalone",

  // Compress responses with gzip
  compress: true,

  // Optimise images
  images: {
    formats: ["image/avif", "image/webp"],
    minimumCacheTTL: 60 * 60 * 24 * 30, // 30 days
  },

  // Reduce powered-by header exposure
  poweredByHeader: false,

  // Security headers applied to every response
  async headers() {
    // Content-Security-Policy
    // - script-src: 'unsafe-inline' required by Next.js hydration scripts
    // - connect-src: local backend HTTP/WS URLs for dev; wss: covers production
    const csp = [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
      "font-src 'self' https://fonts.gstatic.com",
      "img-src 'self' data: blob: https:",
      // media-src is required to play TTS audio blobs (Audio element + blob: URLs)
      "media-src 'self' blob:",
      isDemo
        ? "connect-src 'self'"
        : "connect-src 'self' http://127.0.0.1:8000 http://localhost:8000 wss: ws://127.0.0.1:8000 ws://localhost:8000",
      "frame-ancestors 'none'",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
    ].join("; ");

    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: csp },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-XSS-Protection", value: "1; mode=block" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(self), geolocation=()",
          },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains; preload",
          },
        ],
      },
    ];
  },
};

export default nextConfig;

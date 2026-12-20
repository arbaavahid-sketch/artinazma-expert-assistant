import { NextRequest } from "next/server";
import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

it("protects and forwards generated PNG bytes without attempting to parse JSON", async () => {
  vi.stubEnv("ADMIN_API_KEY", "test-admin-key");
  vi.stubEnv("ADMIN_SESSION_TOKEN", "test-admin-session");
  vi.stubEnv("BACKEND_INTERNAL_URL", "http://backend.test:8000");
  const png = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);
  const upstream = vi.fn(async () => new Response(png, {
    headers: {
      "Content-Type": "image/png",
      "Cache-Control": "private, no-store",
      "Content-Disposition": 'inline; filename="artin-question-734.png"',
    },
  }));
  vi.stubGlobal("fetch", upstream);

  const { GET } = await import("./route");
  const url = "https://example.test/api/admin-proxy/questions/734/generated-image";
  const params = { params: Promise.resolve({ path: ["questions", "734", "generated-image"] }) };

  const unauthenticated = await GET(new NextRequest(url), params);
  expect(unauthenticated.status).toBe(401);
  expect(upstream).not.toHaveBeenCalled();

  const response = await GET(new NextRequest(url, { headers: { cookie: "artin_admin=test-admin-session" } }), params);
  expect(response.status).toBe(200);
  expect(response.headers.get("content-type")).toBe("image/png");
  expect(response.headers.get("cache-control")).toBe("private, no-store");
  expect(new Uint8Array(await response.arrayBuffer())).toEqual(png);
  expect(upstream).toHaveBeenCalledWith("http://backend.test:8000/questions/734/generated-image", expect.objectContaining({
    headers: { "X-Admin-Key": "test-admin-key" },
    cache: "no-store",
  }));
});

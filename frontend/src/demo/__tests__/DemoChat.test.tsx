import { act, fireEvent, render, screen } from "@testing-library/react";
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import DemoChat from "../DemoChat";
import DemoProvider, { DEMO_SITE_URL } from "../DemoProvider";

const network = {
  fetch: vi.fn(),
  xhrOpen: vi.fn(),
  webSocket: vi.fn(),
  eventSource: vi.fn(),
  beacon: vi.fn(),
};

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear();
  vi.stubGlobal("fetch", network.fetch);
  vi.stubGlobal("WebSocket", network.webSocket);
  vi.stubGlobal("EventSource", network.eventSource);
  vi.spyOn(XMLHttpRequest.prototype, "open").mockImplementation(network.xhrOpen);
  Object.defineProperty(navigator, "sendBeacon", { configurable: true, value: network.beacon });
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  Object.values(network).forEach((fn) => fn.mockReset());
});

function expectNoNetwork() {
  expect(network.fetch).not.toHaveBeenCalled();
  expect(network.xhrOpen).not.toHaveBeenCalled();
  expect(network.webSocket).not.toHaveBeenCalled();
  expect(network.eventSource).not.toHaveBeenCalled();
  expect(network.beacon).not.toHaveBeenCalled();
}

async function finishAnswer() {
  await act(async () => {
    await vi.runAllTimersAsync();
  });
}

function renderDemo() {
  return render(
    <DemoProvider>
      <DemoChat />
    </DemoProvider>,
  );
}

describe("demo chat", () => {
  it("shows the demo banner linking back to the project page and the sample brand", () => {
    renderDemo();
    const banner = screen.getByRole("note");
    expect(banner).toHaveTextContent("این یک نسخهٔ نمایشی با پاسخ‌های نمونه است");
    expect(banner.querySelector("a")).toHaveAttribute("href", DEMO_SITE_URL);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("دستیار هوشمند شرکت نمونه");
  });

  it("answers a sample chip with a streamed, cited answer and a product card, without any network", async () => {
    renderDemo();
    fireEvent.click(screen.getByRole("button", { name: /ASTM D5453/ }));
    expect(screen.getByRole("status")).toBeInTheDocument();
    await finishAnswer();
    expect(screen.getAllByText(/UVF/).length).toBeGreaterThan(0);
    expect(screen.getByText("Sulfur Analyzer")).toBeInTheDocument();
    expect(screen.getAllByText("[1]").length).toBeGreaterThan(0);
    expect(screen.getAllByText("[2]").length).toBeGreaterThan(0);
    // The quote action is visibly disabled in the demo.
    expect(screen.getByRole("button", { name: /استعلام قیمت/ })).toBeDisabled();
    expectNoNetwork();
  });

  it("replies to a free-typed question with the demo notice, without any network", async () => {
    renderDemo();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "یک سؤال دلخواه" } });
    fireEvent.keyDown(screen.getByRole("textbox"), { key: "Enter" });
    await finishAnswer();
    expect(screen.getByText(/فقط به سؤال‌های نمونه پاسخ می‌دهد/)).toBeInTheDocument();
    expectNoNetwork();
  });

  it("switches to English with English samples and answers", async () => {
    renderDemo();
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Sample Co. assistant");
    expect(screen.getByRole("note")).toHaveTextContent("This is a demo version with sample answers.");
    fireEvent.click(screen.getByRole("button", { name: /peak tailing/i }));
    await finishAnswer();
    expect(screen.getByText(/Common causes of peak tailing/)).toBeInTheDocument();
    expectNoNetwork();
  });
});

describe("demo bundle sources", () => {
  const src = path.resolve(__dirname, "../..");
  const files: string[] = [];
  (function walk(dir: string) {
    for (const entry of readdirSync(dir)) {
      const full = path.join(dir, entry);
      if (statSync(full).isDirectory()) {
        if (entry !== "__tests__") walk(full);
      } else if (dir.startsWith(path.join(src, "demo")) || /\.demo\.tsx?$/.test(entry)) {
        files.push(full);
      }
    }
  })(src);

  it("covers the demo route files", () => {
    const names = files.map((f) => path.relative(src, f).replace(/\\/g, "/"));
    expect(names).toEqual(expect.arrayContaining(["app/layout.demo.tsx", "app/page.demo.tsx", "demo/DemoChat.tsx", "demo/responder.ts"]));
  });

  it("never names the real company", () => {
    for (const file of files) {
      expect(readFileSync(file, "utf8"), file).not.toMatch(/\bartin|azma|آرتین|آزما(?![؀-ۿ])/i);
    }
  });

  it("imports nothing from the real app (API client, sockets, shared components)", () => {
    for (const file of files) {
      const imports = [...readFileSync(file, "utf8").matchAll(/from\s+["']([^"']+)["']/g)].map((m) => m[1]);
      for (const spec of imports) {
        expect(spec.startsWith(".") || spec.startsWith("@/demo/") || /^(react|react-dom|react-markdown|remark-gfm|lucide-react|next)(\/|$)/.test(spec), `${file}: ${spec}`).toBe(true);
      }
    }
  });
});

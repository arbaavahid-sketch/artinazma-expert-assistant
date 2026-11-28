import { describe, expect, it, vi } from "vitest";
import { chunkAnswer, DEMO_SAMPLES, demoQuestions, findDemoAnswer, normalizeQuestion, streamDemoAnswer } from "../responder";

describe("demo responder", () => {
  it("offers 4-6 sample questions in both languages", () => {
    expect(DEMO_SAMPLES.length).toBeGreaterThanOrEqual(4);
    expect(DEMO_SAMPLES.length).toBeLessThanOrEqual(6);
    expect(demoQuestions("fa")).toHaveLength(DEMO_SAMPLES.length);
    expect(demoQuestions("en").every((q) => /^[\x20-\x7E]+$/.test(q.text))).toBe(true);
  });

  it.each(DEMO_SAMPLES.map((s) => [s.id, s] as const))("answers sample %s in the UI language", (id, sample) => {
    const fa = findDemoAnswer(sample.question.fa, "fa");
    expect(fa.id).toBe(id);
    expect(fa.content).toBe(sample.answer.fa);
    // The English question asked in the English UI gets the English answer.
    const en = findDemoAnswer(sample.question.en, "en");
    expect(en.id).toBe(id);
    expect(en.content).toBe(sample.answer.en);
    expect(en.sources).toEqual(sample.sources.en);
  });

  it("answers the sulfur question like the marketing screenshot", () => {
    const answer = findDemoAnswer("برای اندازه‌گیری گوگرد در گازوئیل طبق ASTM D5453 چه دستگاهی پیشنهاد می‌کنید؟", "fa");
    expect(answer.id).toBe("sulfur-d5453");
    for (const part of ["UVF", "۰٫۵ تا ۱۰٬۰۰۰ ppm", "۵ دقیقه", "بهتر از ۲٪", "[1]", "[2]"]) {
      expect(answer.content).toContain(part);
    }
    expect(answer.sources).toHaveLength(2);
    expect(answer.product?.title).toBe("Sulfur Analyzer");
  });

  it("tolerates Arabic letter forms, spacing and punctuation", () => {
    const typed = "برای اندازه گیري گوگرد در گازوئيل طبق astm d5453 چه دستگاهي پيشنهاد مي کنيد";
    expect(findDemoAnswer(typed, "fa").id).toBe("sulfur-d5453");
    expect(normalizeQuestion("۱۲۳ ABC؟")).toBe("123 abc");
  });

  it("gives a polite demo reply to free-typed questions, in the question's language", () => {
    const fa = findDemoAnswer("قیمت دستگاه چند است؟", "fa");
    expect(fa.id).toBe("fallback");
    expect(fa.content).toContain("نسخهٔ نمایشی");
    expect(fa.sources).toEqual([]);
    const en = findDemoAnswer("What is the weather today?", "fa");
    expect(en.id).toBe("fallback");
    expect(en.content).toContain("demo");
  });

  it("streams the whole answer in pieces and can stop early", async () => {
    vi.useFakeTimers();
    try {
      const text = "یک دو سه\n\nfour five";
      expect(chunkAnswer(text).join("")).toBe(text);
      const seen: string[] = [];
      const done = streamDemoAnswer(text, (s) => seen.push(s), { delayMs: 10 });
      await vi.runAllTimersAsync();
      expect(await done).toBe(text);
      expect(seen.length).toBe(chunkAnswer(text).length);

      const controller = new AbortController();
      const partial = streamDemoAnswer(text, () => controller.abort(), { delayMs: 10, signal: controller.signal });
      await vi.runAllTimersAsync();
      expect(await partial).toBe("یک");
    } finally {
      vi.useRealTimers();
    }
  });
});

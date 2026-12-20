import { describe, expect, it } from "vitest";
import { visualAction, visualReference } from "./assistant-helpers";
import type { ChatMessage } from "@/lib/chat-types";

const distillation: ChatMessage[] = [
  { role: "user", content: "یه نمودار می‌خوام از تقطیر با استاندارد d 86" },
  { role: "assistant", content: "نمودار شماتیک تقطیر ASTM D86.\n```svg\n<svg>code</svg>\n```" },
  { role: "user", content: "به صورت عکس بهم بده" },
  { role: "assistant", content: "فایل SVG را باز کنید." },
];

describe("visual request routing", () => {
  it.each([
    "یه نمودار میخوام از تقطیر با استاندارد d 86",
    "به صورت عکس بهم بده",
    "اینکه فرستادی عکس نیست",
    "ساخت تصویر: یه عکس از نمودار تقطیر",
    "یه عکس از دستگاه کروماتوگرافی برام بساز",
    "Draw a schematic diagram of a GC",
    "Create a picture of a football player", // scope is checked on the server
  ])("routes a natural visual request: %s", prompt => {
    expect(visualAction(prompt, distillation)).toBe("generate");
  });

  it.each([
    "در دستگاه LinteL DB-20-100 تعداد نمودارهای بارگذاری قابل ذخیره چقدر است؟",
    "تعداد نمودارهای بارگذاری قابل ذخیره در دستگاه DB-20-100 رو میخوام",
    "نمودار این روش مربوط به کدام ویرایش ASTM است؟",
    "چگونه نمودار تقطیر را رسم کنیم؟",
    "این نمودار را توضیح بده",
    "عکس واقعی دستگاه را از اینترنت پیدا کن",
    "این عکس را تحلیل کن",
    "How many charts can the instrument store?",
    "سلام",
  ])("keeps informational requests in the appropriate non-generation path: %s", prompt => {
    expect(visualAction(prompt, [], true)).toBeNull();
  });

  it("carries the original technical subject through a correction", () => {
    const reference = visualReference("اینکه فرستادی عکس نیست", distillation);
    expect(reference).toContain("تقطیر با استاندارد d 86");
    expect(reference).not.toContain("<svg>");
    expect(visualReference("یه عکس جدید از یک GC بساز", distillation)).toBe("");
  });

  it("recognizes short edits only when an image is available", () => {
    const history: ChatMessage[] = [{ role: "assistant", content: "تصویر تولید شد", detected_domain: "image-generation", question_id: 3 }];
    expect(visualAction("رنگش رو آبی کن", history)).toBe("edit");
    expect(visualAction("رنگش رو آبی کن", [])).toBeNull();
    expect(visualAction("پس زمینه را سفید کن", [], true)).toBe("edit");
  });
});

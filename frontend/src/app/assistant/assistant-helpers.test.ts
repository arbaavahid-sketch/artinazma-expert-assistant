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
    "یک تصویر آموزشی واقع‌گرایانه از بشر شیشه‌ای آزمایشگاهی روی میز سفید بساز. داخل بشر تا نیمه مایع آبی باشد، یک پس‌زمینه سفید ساده، بدون نوشته و عدد و بدون ظرف دیگر.",
    "یک تصویر از دستگاه GC با پس زمینه سفید میخوام",
    "یه عکس از GC میخوام، پس زمینه را سفید کن",
    "به صورت عکس بهم بده و پس زمینه را سفید کن",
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

  it("distinguishes a new image from edits in a conversation containing an image", () => {
    const history: ChatMessage[] = [{ role: "assistant", content: "تصویر تولید شد", detected_domain: "image-generation", question_id: 3 }];
    expect(visualAction("یک تصویر از بشر آزمایشگاهی بساز و پس زمینه را سفید کن", history)).toBe("generate");
    expect(visualAction("یه عکس از GC با پس زمینه سفید میخوام", history)).toBe("generate");
    expect(visualAction("همین تصویر را ویرایش کن و پس زمینه سفید بساز", history)).toBe("edit");
    expect(visualAction("رنگ مایع داخل بشر را از آبی به سبز تغییر بده. شکل بشر، سطح مایع و پس زمینه سفید را حفظ کن.", history)).toBe("edit");
  });
});

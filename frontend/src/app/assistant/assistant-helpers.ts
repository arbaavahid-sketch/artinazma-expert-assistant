// Runtime adapters and analysis-response helpers for the assistant chat page.
import { generateId } from "@assistant-ui/react";
import type { AttachmentAdapter, ThreadMessageLike } from "@assistant-ui/react";
import { cleanMarkdownText } from "@/lib/chat-helpers";
import type { ChatMessage } from "@/lib/chat-types";

export const imageAttachmentAdapter: AttachmentAdapter = {
  accept: "image/*",
  async add({ file }) {
    return {
      id: generateId(),
      type: "image",
      name: file.name,
      contentType: file.type,
      file,
      status: { type: "requires-action", reason: "composer-send" },
    };
  },
  async send(attachment) {
    // The existing analysis endpoint accepts the original File in FormData.
    return { ...attachment, status: { type: "complete" }, content: [] };
  },
  async remove() {},
};

export function convertChatMessage(item: ChatMessage): ThreadMessageLike {
  return {
    role: item.role,
    content: [{ type: "text", text: item.role === "assistant" ? cleanMarkdownText(item.content) : item.content }],
  };
}

export type AnalysisResponse = Record<string, unknown> & {
  ai_analysis?: string;
  error?: string;
  detail?: string;
  file_name?: string;
  file_url?: string;
  file_type?: string;
  test_type?: string;
  test_type_label?: string;
  image_type?: string;
  image_type_label?: string;
};

export async function readAnalysisResponse(res: Response): Promise<AnalysisResponse> {
  let data: AnalysisResponse = {};

  try {
    data = await res.json();
  } catch {
    data = {};
  }

  if (!res.ok) {
    const detail =
      data.detail ||
      data.error ||
      (res.status >= 500
        ? "Backend connection failed. Make sure the FastAPI server is running on port 8000."
        : `HTTP ${res.status}`);
    throw new Error(detail);
  }

  return data;
}

export function formatAnalysisUploadError(error: unknown, kind: "file" | "image", isEn: boolean) {
  const message = error instanceof Error ? error.message : "";
  const looksLikeBackendDown =
    !message ||
    /failed to fetch|network error|econnrefused|econnreset|socket hang up|fetch failed|connection/i.test(message);

  if (looksLikeBackendDown) {
    return isEn
      ? "Could not connect to the analysis server. Please make sure the backend is running on port 8000, then try again."
      : "اتصال به سرور تحلیل برقرار نشد. لطفا مطمئن شوید بک‌اند روی پورت 8000 اجراست و دوباره امتحان کنید.";
  }

  const label = kind === "image"
    ? isEn ? "image" : "عکس"
    : isEn ? "file" : "فایل";

  return isEn
    ? `Upload or analysis failed for this ${label}: ${message}`
    : `خطا در آپلود یا تحلیل ${label}: ${message}`;
}


type VisualAction = "generate" | "edit";

const visualSubject = /عکس|تصویر|نمودار|دیاگرام|اینفوگرافیک|شماتیک|\b(?:image|picture|photo|diagram|chart|graph|illustration|infographic|schematic)\b/i;
const visualCreation = /بساز|تولید کن|طراحی کن|ایجاد کن|رسم کن|بکش|آماده کن|می\s*خوا(?:هم|م|ین|ی)|م[یي]خوام|(?:برام|برایم|بهم|به من)\s*(?:بده|بفرست)|\b(?:generate|create|draw|render|make|plot|want|give me|send me)\b/i;
const explicitCreation = /بساز|تولید کن|طراحی کن|ایجاد کن|رسم کن|بکش|آماده کن|\b(?:generate|create|draw|render|plot|make an?|make me)\b/i;
const visualConversion = /(?:به\s*(?:صورت|شکل|قالب)|بصورت|بشکل)\s*(?:یک\s+)?(?:عکس|تصویر|png|jpg|jpeg)|(?:عکس|تصویر)\s*(?:بهم|به من|برام|برایم)\s*(?:بده|بفرست)|\b(?:as|into|in the form of)\s+(?:an?\s+)?(?:image|picture|photo|png|jpg)\b/i;
const visualCorrection = /(?:عکس|تصویر)\s*(?:نیست|نبود)|(?:خود|اصل)\s*(?:عکس|تصویر)\s*(?:رو|را)?\s*(?:بده|بفرست)|\b(?:not an image|not a picture|not a photo|actual image)\b/i;
const relativeVisual = /همین|همون|همان|قبلی|بالا|این(?:\s|$)|\b(?:this|that|same|previous|above|it)\b/i;
const explicitEdit = /ویرایش(?:ش)?\s+کن|اصلاح کن|تغییر بده|عوض کن|حذف کن|اضافه کن|کوچک(?:تر)? کن|بزرگ(?:تر)? کن|(?:قرمز|آبی|سفید|سیاه|سبز|زرد|مشکی|روشن|تیره|شفاف)\s*کن|\b(?:edit|modify|change|remove|recolor|resize|crop|replace|make it)\b/i;
const contextualEdit = /رنگش|رنگ آن|پس زمینه/i;

function normalizedVisualText(text: string): string {
  return text.replace(/[يى]/g, "ی").replace(/ك/g, "ک").replace(/\u200c/g, " ").replace(/\s+/g, " ").trim();
}

function isVisualFollowup(text: string): boolean {
  return visualConversion.test(text) || visualCorrection.test(text) || relativeVisual.test(text);
}

export function visualAction(prompt: string, history: ChatMessage[] = [], hasAttachment = false): VisualAction | null {
  const text = normalizedVisualText(prompt);
  if (/^(?:ویرایش تصویر|edit image)\s*[:：]/i.test(text)) return "edit";
  if (/^(?:ساخت تصویر(?: سریع)?|generate image(?: fast)?)\s*[:：]/i.test(text)) return "generate";

  const lastAssistant = [...history].reverse().find(message => message.role === "assistant");
  const previousImage = lastAssistant?.detected_domain === "image-generation" && !!lastAssistant.question_id;

  // Describing or analyzing an existing picture is a separate tool. Similarly,
  // a factual question about a graph or catalog photo must stay in normal chat.
  const informational = /(?:تحلیل|توضیح|تفسیر|مشخصات|اطلاعات|لینک|تعداد|معنی|راهنمایی)\s*(?:را|رو)?\s*(?:کن|بده|می\s*خوام)|(?:از اینترنت|عکس واقعی|عکس کاتالوگ)|\b(?:explain|interpret|analy[sz]e|how many|find a photo|real photo)\b/i;
  if (informational.test(text) && !visualConversion.test(text) && !visualCorrection.test(text)) return null;
  const capacityQuestion = /تعداد\s+(?:نمودار|تصویر|عکس)|ظرفیت\s+(?:ذخیره|ثبت)|(?:چند|چقدر).{0,55}(?:قابل ذخیره|ذخیره می|ذخیره کرد)|می\s*خوا(?:هم|م)\s+بدونم|چگونه|چطور|چجوری|\b(?:how to|how do I)\b/i;
  if (capacityQuestion.test(text) && !visualConversion.test(text) && !visualCorrection.test(text)) return null;
  const hasVisualSubject = visualSubject.test(text);
  const hasImage = hasAttachment || previousImage;
  const asksForANewVisual = explicitCreation.test(text) || (visualCreation.test(text) && /^(?:می\s*خوا(?:هم|م)\s+)?(?:یه|یک)\s+(?:عکس|تصویر|نمودار|دیاگرام|اینفوگرافیک)|\b(?:i want|give me) an? (?:image|picture|photo|diagram|chart)\b/i.test(text));
  if (!hasImage && (visualConversion.test(text) || visualCorrection.test(text))) return "generate";
  // A new visual can specify a white background or a color. Those descriptions
  // do not make a creation request an edit, even in a chat with an older image.
  if (explicitEdit.test(text) && (hasVisualSubject || hasImage)
    && (!asksForANewVisual || (hasImage && relativeVisual.test(text)))) return "edit";
  if (visualConversion.test(text) || visualCorrection.test(text)) return "generate";
  if (hasVisualSubject && (visualCreation.test(text) || /(?:عکس|تصویر|نمودار|دیاگرام|شماتیک).{0,65}(?:بده|بفرست|نشون بده|نشان بده)(?:[.!؟?]|$)/i.test(text) || /^(?:(?:یه|یک|لطفا|لطفاً)\s+)?(?:عکس|تصویر|نمودار|دیاگرام|اینفوگرافیک)\s+(?:از|برای)\s/i.test(text))) return "generate";
  if (hasImage && (contextualEdit.test(text) || explicitEdit.test(text))) return "edit";
  return null;
}

export function visualReference(prompt: string, history: ChatMessage[]): string {
  if (!isVisualFollowup(normalizedVisualText(prompt))) return "";
  const recent = history.slice(-10);
  // A correction such as «به صورت عکس بهم بده» needs the original subject,
  // not just the previous correction or the code the text model returned.
  const topic = [...recent].reverse().find(message => message.role === "user" && !isVisualFollowup(normalizedVisualText(message.content)));
  const lastAssistant = [...recent].reverse().find(message => message.role === "assistant");
  const explanation = lastAssistant?.content.replace(/```[\s\S]*?```/g, "").replace(/<svg\b[\s\S]*?<\/svg>/gi, "").trim();
  return [topic?.content && `Previous user request: ${topic.content.slice(0, 1800)}`, explanation && `Previous answer: ${explanation.slice(0, 1800)}`]
    .filter(Boolean).join("\n\n");
}

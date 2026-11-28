"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, FileText, FlaskConical, Languages, Moon, RotateCcw, Send, Sun, Square } from "lucide-react";
import { useDemo } from "./DemoProvider";
import {
  demoQuestions,
  findDemoAnswer,
  streamDemoAnswer,
  type DemoAnswer,
  type DemoLocale,
} from "./responder";

type DemoMessage =
  | { role: "user"; content: string }
  | { role: "assistant"; content: string; answer: DemoAnswer; done: boolean };

const TEXT = {
  fa: {
    brand: "دستیار هوشمند شرکت نمونه",
    tagline: "دستیار فنی تجهیزات آزمایشگاهی و آنالیز",
    heroTitle: "از دستیار بپرسید",
    heroText: "یکی از سؤال‌های نمونه را انتخاب کنید تا ببینید دستیار چطور با استناد به منابع پاسخ می‌دهد.",
    samples: "سؤال‌های نمونه",
    more: "سؤال نمونهٔ دیگر",
    placeholder: "سؤال خود را بنویسید… (در نسخهٔ نمایشی فقط سؤال‌های نمونه پاسخ دارند)",
    send: "ارسال",
    stop: "توقف",
    newChat: "گفتگوی تازه",
    language: "English",
    theme: "تغییر پوسته",
    waiting: "دستیار در حال بررسی منابع و نوشتن پاسخ است",
    waitingSub: "بانک دانش، استانداردها و کاتالوگ محصولات",
    sources: "منابع",
    product: "دستگاه مرتبط پیشنهادی",
    quote: "استعلام قیمت",
    quoteDisabled: "در نسخهٔ نمایشی غیرفعال است",
    conversation: "گفتگو",
  },
  en: {
    brand: "Sample Co. assistant",
    tagline: "Technical assistant for lab instruments and analysis",
    heroTitle: "Ask the assistant",
    heroText: "Pick one of the sample questions to see how the assistant answers with cited sources.",
    samples: "Sample questions",
    more: "Try another sample question",
    placeholder: "Type a question… (in the demo only the sample questions have answers)",
    send: "Send",
    stop: "Stop",
    newChat: "New chat",
    language: "فارسی",
    theme: "Toggle theme",
    waiting: "The assistant is checking sources and writing",
    waitingSub: "Knowledge base, standards and product catalog",
    sources: "Sources",
    product: "Suggested related device",
    quote: "Request a quote",
    quoteDisabled: "Disabled in the demo",
    conversation: "Conversation",
  },
} as const;

/** Wraps [1], [2] … citation markers in a badge. */
function withCitations(text: string) {
  const parts = text.split(/(\[\d+\])/g);
  return parts.map((part, i) =>
    /^\[\d+\]$/.test(part) ? (
      <sup
        key={i}
        className="mx-0.5 rounded-md bg-[var(--color-info-bg)] px-1.5 py-0.5 text-[11px] font-black text-[var(--color-info-text)]"
      >
        {part}
      </sup>
    ) : (
      part
    ),
  );
}

function cite(children: React.ReactNode): React.ReactNode {
  if (typeof children === "string") return withCitations(children);
  if (Array.isArray(children)) return children.map((c, i) => (typeof c === "string" ? <span key={i}>{withCitations(c)}</span> : c));
  return children;
}

function AnswerMarkdown({ content, locale }: { content: string; locale: DemoLocale }) {
  return (
    <div className={locale === "fa" ? "ai-markdown rtl-markdown chat-answer" : "ai-markdown ltr-markdown chat-answer-en"}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h2: ({ children }) => <h2 className="ai-md-title">{children}</h2>,
          h3: ({ children }) => <h3 className="ai-md-section">{children}</h3>,
          p: ({ children }) => <p className="ai-md-paragraph">{cite(children)}</p>,
          ul: ({ children }) => <ul className="ai-md-list">{children}</ul>,
          ol: ({ children }) => <ol className="ai-md-list ai-md-ordered">{children}</ol>,
          li: ({ children }) => <li className="ai-md-list-item">{cite(children)}</li>,
          strong: ({ children }) => <strong className="ai-md-strong">{children}</strong>,
          table: ({ children }) => (
            <div className="ai-md-table-wrap" tabIndex={0} role="region">
              <table className="ai-md-table">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="ai-md-th">{children}</th>,
          td: ({ children }) => <td className="ai-md-td">{children}</td>,
          blockquote: ({ children }) => (
            <blockquote className="my-3 border-s-4 border-[var(--color-info-border)] ps-3 text-sm text-[var(--text-subtle)]">
              {children}
            </blockquote>
          ),
          a: ({ children }) => <span>{children}</span>,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

function WaitingBubble({ locale }: { locale: DemoLocale }) {
  const t = TEXT[locale];
  return (
    <div className="flex justify-start" role="status" aria-live="polite">
      <div className="flex max-w-[88%] items-center gap-3 rounded-2xl border border-[var(--border-soft)] bg-[var(--surface)] px-3.5 py-2.5 sm:px-4 sm:py-3">
        <div className="relative shrink-0">
          <span className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border-soft)] bg-[var(--color-info-bg)] text-[var(--color-info-text)]">
            <Bot size={17} aria-hidden="true" />
          </span>
          <span className="absolute -bottom-0.5 -start-0.5 flex h-3 w-3 items-center justify-center rounded-full bg-[var(--brand-fill)] ring-2 ring-[var(--surface)]">
            <span className="h-1.5 w-1.5 animate-ping rounded-full bg-white" />
          </span>
        </div>
        <div className="flex min-w-0 flex-col">
          <span className="flex items-center gap-1.5 text-sm font-semibold text-[var(--foreground)]">
            {t.waiting}
            <span className="flex gap-1" aria-hidden="true">
              <span className="h-1 w-1 animate-[typing_1.2s_ease-in-out_infinite] rounded-full bg-[var(--brand-accent)]" />
              <span className="h-1 w-1 animate-[typing_1.2s_ease-in-out_infinite] rounded-full bg-[var(--brand-accent)] [animation-delay:200ms]" />
              <span className="h-1 w-1 animate-[typing_1.2s_ease-in-out_infinite] rounded-full bg-[var(--brand-accent)] [animation-delay:400ms]" />
            </span>
          </span>
          <span className="text-xs text-[var(--text-subtle)]">{t.waitingSub}</span>
        </div>
      </div>
    </div>
  );
}

function AssistantBubble({ message, locale }: { message: Extract<DemoMessage, { role: "assistant" }>; locale: DemoLocale }) {
  const t = TEXT[locale];
  const { answer } = message;
  return (
    <div className="flex justify-start">
      <div className="ai-message-card w-full rounded-3xl border border-[var(--border-soft)] bg-[var(--surface)] p-4 shadow-sm sm:p-5">
        <div className="mb-2 flex items-center gap-2 text-xs font-bold text-[var(--text-subtle)]">
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--color-info-bg)] text-[var(--color-info-text)]">
            <Bot size={15} aria-hidden="true" />
          </span>
          {t.brand}
        </div>
        <AnswerMarkdown content={message.content} locale={locale} />
        {!message.done && (
          <span className="ms-1 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-[var(--brand-accent)] align-middle" aria-hidden="true" />
        )}

        {message.done && answer.sources.length > 0 && (
          <div className="mt-4 rounded-2xl border border-[var(--border-soft)] bg-[var(--surface-soft)] p-3">
            <div className="mb-2 text-xs font-black text-[var(--text-muted)]">{t.sources}</div>
            <ol className="space-y-1.5">
              {answer.sources.map((source, i) => (
                <li key={source.title} className="flex items-start gap-2 text-xs leading-6 text-[var(--text-muted)]">
                  <span className="shrink-0 rounded-md bg-[var(--color-info-bg)] px-1.5 font-black text-[var(--color-info-text)]">
                    [{i + 1}]
                  </span>
                  <FileText size={14} className="mt-1 shrink-0 text-[var(--text-subtle)]" aria-hidden="true" />
                  <span>
                    <span className="font-bold text-[var(--foreground)]">{source.title}</span>
                    <span className="text-[var(--text-subtle)]"> · {source.note}</span>
                  </span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {message.done && answer.product && (
          <div className="mt-4 overflow-hidden rounded-[24px] border border-[var(--border-soft)] bg-[var(--surface)] shadow-sm md:max-w-md">
            <div className="flex gap-4 p-4">
              <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl bg-[var(--color-info-bg)] text-[var(--color-info-text)]">
                <FlaskConical size={34} strokeWidth={1.6} aria-hidden="true" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-black text-[var(--foreground)]" dir="ltr" style={{ textAlign: "start" }}>
                  {answer.product.title}
                </div>
                <div className="mt-1.5 text-xs leading-6 text-[var(--text-subtle)]">{answer.product.subtitle}</div>
                <span className="mt-2 inline-block rounded-full bg-[var(--color-info-bg)] px-3 py-1 text-xs font-bold text-[var(--color-info-text)]">
                  {t.product}
                </span>
              </div>
            </div>
            <div className="border-t border-[var(--border-soft)] p-3">
              <button
                type="button"
                disabled
                title={t.quoteDisabled}
                className="ui-btn ui-btn-primary flex w-full cursor-not-allowed items-center justify-center gap-1.5 rounded-2xl px-3 py-2.5 text-xs font-black opacity-60"
              >
                <Send size={14} aria-hidden="true" />
                {t.quote} · {t.quoteDisabled}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/** The demo chat screen: scripted answers only, no network. */
export default function DemoChat() {
  const { locale, setLocale, dark, setDark } = useDemo();
  const t = TEXT[locale];
  const [messages, setMessages] = useState<DemoMessage[]>([]);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const busy = waiting || streaming;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages, waiting]);

  useEffect(
    () => () => {
      abortRef.current?.abort();
      if (timerRef.current) clearTimeout(timerRef.current);
    },
    [],
  );

  function ask(question: string) {
    const text = question.trim();
    if (!text || busy) return;
    const answer = findDemoAnswer(text, locale);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setWaiting(true);
    // A short "thinking" pause before the reply starts streaming.
    timerRef.current = setTimeout(() => {
      setWaiting(false);
      setStreaming(true);
      setMessages((prev) => [...prev, { role: "assistant", content: "", answer, done: false }]);
      const controller = new AbortController();
      abortRef.current = controller;
      const update = (content: string, done: boolean) =>
        setMessages((prev) => {
          const next = prev.slice();
          const last = next[next.length - 1];
          if (last?.role === "assistant") next[next.length - 1] = { ...last, content, done };
          return next;
        });
      void streamDemoAnswer(answer.content, (soFar) => update(soFar, false), { signal: controller.signal }).then(
        (final) => {
          update(final, true);
          setStreaming(false);
        },
      );
    }, 700);
  }

  function stop() {
    abortRef.current?.abort();
  }

  function reset() {
    abortRef.current?.abort();
    if (timerRef.current) clearTimeout(timerRef.current);
    setWaiting(false);
    setStreaming(false);
    setMessages([]);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    ask(input);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask(input);
    }
  }

  const asked = new Set(messages.filter((m) => m.role === "assistant").map((m) => (m.role === "assistant" ? m.answer.id : "")));
  const questions = demoQuestions(locale);
  const remaining = questions.filter((q) => !asked.has(q.id));

  const chips = (list: { id: string; text: string }[]) => (
    <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
      {list.map((q) => (
        <button
          key={q.id}
          type="button"
          disabled={busy}
          onClick={() => ask(q.text)}
          className="inline-flex min-h-16 w-full items-center justify-center whitespace-normal rounded-2xl border border-[var(--color-info-border)] bg-[var(--color-info-bg)] px-4 py-3 text-center text-sm font-bold leading-6 text-[var(--color-info-text)] transition hover:brightness-95 disabled:opacity-50"
        >
          {q.text}
        </button>
      ))}
    </div>
  );

  const composer = (
    <form onSubmit={onSubmit} className="mx-auto flex w-full max-w-[780px] items-end gap-2 rounded-3xl border border-[var(--border-soft)] bg-[var(--surface)] p-2 shadow-sm">
      <label htmlFor="demo-input" className="sr-only">
        {t.placeholder}
      </label>
      <textarea
        id="demo-input"
        rows={1}
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={t.placeholder}
        className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm text-[var(--foreground)] outline-none placeholder:text-[var(--text-subtle)]"
      />
      {streaming ? (
        <button type="button" onClick={stop} aria-label={t.stop} title={t.stop} className="ui-btn ui-btn-ghost flex h-11 w-11 items-center justify-center rounded-2xl">
          <Square size={16} aria-hidden="true" />
        </button>
      ) : (
        <button
          type="submit"
          disabled={!input.trim() || busy}
          aria-label={t.send}
          title={t.send}
          className="ui-btn ui-btn-primary flex h-11 w-11 items-center justify-center rounded-2xl disabled:opacity-50"
        >
          <Send size={16} className={locale === "fa" ? "-scale-x-100" : undefined} aria-hidden="true" />
        </button>
      )}
    </form>
  );

  return (
    <section className="flex h-full flex-col bg-[var(--background)]">
      <header className="flex shrink-0 items-center justify-between gap-2 border-b border-[var(--border-soft)] bg-[var(--surface)] px-3 py-2 sm:gap-3 sm:px-4 sm:py-2.5">
        {/* On a phone the title gets the room: buttons shrink to icons and the tagline hides. */}
        <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--brand-fill)] text-white sm:h-9 sm:w-9">
            <Bot size={18} aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <h1 className="text-[13px]! font-black leading-5! sm:truncate sm:text-base! sm:leading-6!">{t.brand}</h1>
            <p className="hidden truncate text-xs text-[var(--text-subtle)] sm:block">{t.tagline}</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={reset}
              aria-label={t.newChat}
              title={t.newChat}
              className="ui-btn ui-btn-ghost flex h-8 min-w-8 items-center justify-center gap-1.5 rounded-xl px-2 text-xs font-bold sm:px-2.5"
            >
              <RotateCcw size={14} aria-hidden="true" />
              <span className="hidden sm:inline">{t.newChat}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setLocale(locale === "fa" ? "en" : "fa")}
            aria-label={t.language}
            title={t.language}
            className="ui-btn ui-btn-ghost flex h-8 min-w-8 items-center justify-center gap-1.5 rounded-xl px-2 text-xs font-bold sm:px-2.5"
          >
            <Languages size={14} aria-hidden="true" />
            <span className="hidden sm:inline">{t.language}</span>
            <span className="sm:hidden" aria-hidden="true">{locale === "fa" ? "EN" : "فا"}</span>
          </button>
          <button
            type="button"
            onClick={() => setDark(!dark)}
            aria-label={t.theme}
            title={t.theme}
            className="ui-btn ui-btn-ghost flex h-8 w-8 items-center justify-center rounded-xl"
          >
            {dark ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
          </button>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-5xl px-3 py-4 md:px-6 md:py-6">
          {messages.length === 0 ? (
            <div className="mx-auto flex max-w-[780px] flex-col gap-6 pt-4 sm:pt-10">
              <div className="text-center">
                <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[var(--color-info-bg)] text-[var(--color-info-text)]">
                  <FlaskConical size={22} aria-hidden="true" />
                </span>
                <h2 className="text-h2 font-black">{t.heroTitle}</h2>
                <p className="mx-auto mt-1 max-w-lg text-sm text-[var(--text-subtle)]">{t.heroText}</p>
              </div>
              {composer}
              <div>
                <div className="mb-2 text-xs font-black text-[var(--text-muted)]">{t.samples}</div>
                {chips(questions)}
              </div>
            </div>
          ) : (
            <div className="mx-auto w-full max-w-[780px] space-y-6 pb-3" role="log" aria-live="polite" aria-label={t.conversation}>
              {messages.map((m, i) =>
                m.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[85%] whitespace-pre-wrap rounded-3xl bg-[var(--brand-fill)] px-4 py-2.5 text-sm leading-7 text-white">
                      {m.content}
                    </div>
                  </div>
                ) : (
                  <AssistantBubble key={i} message={m} locale={locale} />
                ),
              )}
              {waiting && <WaitingBubble locale={locale} />}
              {!busy && (
                <div>
                  <div className="mb-2 text-xs font-black text-[var(--text-muted)]">{remaining.length ? t.more : t.samples}</div>
                  {chips(remaining.length ? remaining : questions)}
                </div>
              )}
              <div ref={endRef} />
            </div>
          )}
        </div>
      </div>

      {messages.length > 0 && <div className="shrink-0 px-3 pb-3 pt-1">{composer}</div>}
    </section>
  );
}

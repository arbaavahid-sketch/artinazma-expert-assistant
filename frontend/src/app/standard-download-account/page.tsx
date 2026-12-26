"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { apiUrl, customerFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type StandardDownload = { designation: string; download_url: string; official_url: string };

function GoogleAccountConnection() {
  const { locale, dir } = useI18n();
  const en = locale === "en";
  const params = useSearchParams();
  const status = params.get("status");
  const edition = params.get("edition");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [download, setDownload] = useState<StandardDownload | null>(null);

  useEffect(() => {
    if (status !== "connected" || !edition) return;
    const controller = new AbortController();
    const query = new URLSearchParams({ edition });
    const options = { signal: controller.signal, cache: "no-store" as const };

    async function resumeDownload() {
      try {
        const session = await customerFetch(apiUrl("/customers/access"), options);
        if (session.status === 401) return;
        if (!session.ok) throw new Error();
        const response = await customerFetch(apiUrl(`/customers/standard-google/download?${query}`), {
          ...options, method: "POST",
        });
        if (response.status === 401) return;
        if (!response.ok) {
          if (response.status === 403) {
            setError(en ? "This Artin account does not have a verified Google email." : "ایمیل گوگل برای این حساب آرتین تأیید نشده است.");
            return;
          }
          throw new Error();
        }
        setDownload(await response.json());
      } catch {
        if (!controller.signal.aborted) {
          setError(en ? "Could not open Drive access for this PDF. Request it again in Artin." : "دسترسی گوگل‌درایو برای این PDF برقرار نشد. دوباره در گفت‌وگو درخواستش کن.");
        }
      }
    }

    void resumeDownload();
    return () => controller.abort();
  }, [edition, en, status]);

  async function connect() {
    setBusy(true);
    setError("");
    try {
      const session = await customerFetch(apiUrl("/customers/access"), { cache: "no-store" });
      if (session.status === 401) return;
      if (!session.ok) throw new Error();
      const query = edition ? `?${new URLSearchParams({ edition })}` : "";
      const response = await customerFetch(apiUrl(`/customers/standard-google/start${query}`), { method: "POST" });
      if (response.status === 401) return;
      if (response.status === 503) {
        setError(en ? "Google account verification is not configured." : "اتصال به گوگل هنوز روی سرور تنظیم نشده است.");
        return;
      }
      if (!response.ok) throw new Error();
      const { authorization_url } = await response.json();
      const url = new URL(authorization_url);
      if (url.origin !== "https://accounts.google.com") throw new Error();
      window.location.assign(url.href);
    } catch {
      setError(en ? "Could not start Google verification." : "شروع تأیید حساب گوگل ممکن نشد.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section dir={dir} className="mx-auto max-w-xl px-5 py-10">
      <h1 className="text-xl font-semibold text-[var(--foreground)]">
        {en ? "Google account for standard downloads" : "حساب گوگل برای دانلود استاندارد"}
      </h1>
      {status === "connected" ? (
        <>
          <p role="status" className="mt-4 text-sm leading-7 text-[var(--foreground)]">
            {en ? "Google account verified." : "حساب گوگل تأیید شد."}
            {!edition && (en ? " Return to the chat and request the PDF again." : " به گفت‌وگو برگردید و PDF استاندارد را درخواست کنید.")}
            {edition && !download && !error && (en ? " Preparing your PDF download…" : " در حال آماده‌کردن لینک دانلود PDF…")}
          </p>
          {download && (
            <div className="mt-4 flex flex-wrap gap-4 text-sm">
              <a href={download.download_url} className="rounded-xl bg-[var(--brand-fill)] px-4 py-2 font-semibold text-white">
                {en ? "Download PDF" : "دانلود PDF"} <bdi>{download.designation}</bdi>
              </a>
              <a href={download.official_url} className="py-2 text-[var(--foreground)] underline">
                {en ? "Official ASTM page" : "صفحهٔ رسمی ASTM"}
              </a>
            </div>
          )}
          {error && <p role="alert" className="mt-3 text-sm text-[var(--color-danger-text)]">{error}</p>}
        </>
      ) : (
        <>
          <p className="mt-4 text-sm leading-7 text-[var(--text-muted)]">
            {en ? "Choose the Gmail or Google Workspace account whose email matches your Artin account." : "حساب Gmail یا Google Workspace با همان ایمیل ثبت‌شده در آرتین را انتخاب کنید."}
          </p>
          <button type="button" disabled={busy} onClick={connect} className="mt-4 rounded-xl bg-[var(--brand-fill)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
            {en ? "Verify with Google" : "تأیید حساب با گوگل"}
          </button>
          {(error || status === "failed") && (
            <p role="alert" className="mt-3 text-sm text-[var(--color-danger-text)]">
              {error || (en ? "Google could not verify an account with your Artin email." : "تأیید حساب گوگل با ایمیل ثبت‌شده در آرتین انجام نشد.")}
            </p>
          )}
        </>
      )}
      <div className="mt-5">
        <a href="/assistant" className="text-sm text-[var(--foreground)] underline">
          {en ? "Back to Artin chat" : "بازگشت به گفت‌وگوی آرتین"}
        </a>
      </div>
    </section>
  );
}

export default function StandardDownloadAccountPage() {
  return (
    <Suspense>
      <GoogleAccountConnection />
    </Suspense>
  );
}

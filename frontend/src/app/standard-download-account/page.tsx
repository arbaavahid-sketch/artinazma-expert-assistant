"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { apiUrl, customerFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function GoogleAccountConnection() {
  const { locale, dir } = useI18n();
  const en = locale === "en";
  const status = useSearchParams().get("status");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function connect() {
    setBusy(true);
    setError("");
    try {
      const session = await customerFetch(apiUrl("/customers/access"), { cache: "no-store" });
      if (session.status === 401) return;
      if (!session.ok) throw new Error();
      const response = await customerFetch(apiUrl("/customers/standard-google/start"), { method: "POST" });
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
        <p role="status" className="mt-4 text-sm leading-7 text-[var(--foreground)]">
          {en ? "Account verified. Return to the chat and request the PDF again." : "حساب گوگل تأیید شد. به گفت‌وگو برگردید و دوباره PDF استاندارد را درخواست کنید."}
        </p>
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

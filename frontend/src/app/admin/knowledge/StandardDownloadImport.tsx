"use client";

import { useState, type FormEvent } from "react";
import { Download, UploadCloud } from "lucide-react";
import { adminUrl } from "@/lib/api";

const endpoint = "/admin/knowledge/standard-downloads";

type ImportResult = { added: number; unchanged: number; registered: number };

export default function StandardDownloadImport({ isEn }: { isEn: boolean }) {
  const [file, setFile] = useState<File | null>(null);
  const [sharedReference, setSharedReference] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || !confirmed || importing) return;
    setResult(null);
    setError("");
    if (file.size > 5_000_000) {
      setError(isEn ? "Choose a CSV file no larger than 5 MB." : "حجم فایل CSV باید حداکثر ۵ مگابایت باشد.");
      return;
    }

    setImporting(true);
    try {
      const response = await fetch(adminUrl(`${endpoint}/import`), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          csv: await file.text(),
          shared_license_reference: sharedReference.trim(),
          confirmed_customer_distribution: confirmed,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        const detail = data.detail;
        if (typeof detail === "string") {
          setError(detail);
        } else if (typeof detail?.message === "string") {
          const row = detail.row;
          setError(row ? `${isEn ? "CSV row" : "ردیف CSV"} ${row} — ${detail.message}` : detail.message);
        } else {
          setError(isEn ? "The CSV could not be imported." : "فهرست CSV ثبت نشد.");
        }
        return;
      }
      setResult(data);
      setConfirmed(false);
    } catch {
      setError(isEn ? "Could not read the file or reach the server." : "خواندن فایل یا ارتباط با سرور ناموفق بود.");
    } finally {
      setImporting(false);
    }
  }

  return (
    <section aria-labelledby="standard-download-import-heading" className="mb-6 rounded-2xl border border-[var(--border-soft)] bg-[var(--surface)] p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="standard-download-import-heading" className="text-lg font-semibold text-[var(--foreground)]">
            {isEn ? "Import approved ASTM downloads" : "ورود گروهی دانلودهای مجاز ASTM"}
          </h2>
          <p className="mt-1 text-sm leading-6 text-[var(--text-muted)]">
            {isEn
              ? "Upload a UTF-8 CSV using the template or a filtered Drive inventory. Existing PDFs stay in Drive."
              : "الگوی CSV یا فهرست فیلترشدهٔ موجودی Drive را با کدگذاری UTF-8 وارد کنید. نیازی به بارگذاری دوبارهٔ PDFها نیست."}
          </p>
        </div>
        <a
          href={adminUrl(`${endpoint}/template`)}
          download
          className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-soft)] px-3 py-2 text-sm font-medium text-[var(--foreground)]"
        >
          <Download size={16} aria-hidden="true" />
          {isEn ? "Download CSV template" : "دانلود الگوی CSV"}
        </a>
      </div>
      <form onSubmit={submit} className="mt-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid gap-1 text-sm font-medium text-[var(--foreground)]">
            {isEn ? "CSV file" : "فایل CSV"}
            <input
              type="file"
              accept=".csv,text/csv"
              required
              disabled={importing}
              onChange={(event) => {
                setFile(event.target.files?.[0] ?? null);
                setConfirmed(false);
                setError("");
                setResult(null);
              }}
              className="min-w-0 rounded-xl border border-[var(--border-soft)] px-3 py-2 text-sm"
            />
          </label>
          <label className="grid gap-1 text-sm font-medium text-[var(--foreground)]">
            {isEn ? "Shared license reference (optional)" : "مرجع مشترک مجوز (اختیاری)"}
            <input
              type="text"
              value={sharedReference}
              maxLength={500}
              disabled={importing}
              onChange={(event) => {
                setSharedReference(event.target.value);
                setConfirmed(false);
              }}
              className="min-w-0 rounded-xl border border-[var(--border-soft)] px-3 py-2 text-sm"
            />
          </label>
        </div>
        <p className="text-sm text-[var(--text-muted)]">
          {isEn ? "The shared reference fills blank license_reference cells." : "برای ردیف‌هایی که مرجع مجوز در CSV خالی است، از مرجع مشترک استفاده می‌شود."}
        </p>
        <label className="flex items-start gap-2 text-sm leading-6 text-[var(--foreground)]">
          <input
            type="checkbox"
            required
            checked={confirmed}
            disabled={importing}
            onChange={(event) => setConfirmed(event.target.checked)}
            className="mt-1"
          />
          {isEn
            ? "I confirm that distribution of every listed PDF to verified Artin customers is authorized."
            : "تأیید می‌کنم که ارائهٔ PDF همهٔ ویرایش‌های این فهرست به مشتریان تأییدشدهٔ آرتین مجاز است."}
        </label>
        <button
          type="submit"
          disabled={!file || !confirmed || importing}
          className="inline-flex items-center gap-2 rounded-xl bg-[var(--brand-fill)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          <UploadCloud size={16} aria-hidden="true" />
          {importing ? (isEn ? "Importing…" : "در حال ثبت…") : (isEn ? "Import approved editions" : "ثبت نسخه‌های مجاز")}
        </button>
      </form>
      {error && <p role="alert" className="mt-3 text-sm text-[var(--color-danger-text)]">{error}</p>}
      {result && (
        <p role="status" className="mt-3 text-sm text-[var(--color-success-text)]">
          {isEn
            ? `Added ${result.added} editions. ${result.unchanged} already registered. Total registered: ${result.registered}.`
            : `${result.added} ویرایش ثبت شد. ${result.unchanged} ویرایش از قبل ثبت شده بود. مجموع فهرست ${result.registered} ویرایش است.`}
        </p>
      )}
    </section>
  );
}

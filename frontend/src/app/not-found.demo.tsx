import Link from "next/link";

export default function DemoNotFound() {
  return (
    <section className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-h2 font-black">این بخش در نسخهٔ نمایشی وجود ندارد</h1>
      <p className="text-sm text-[var(--text-subtle)]">This section is not part of the demo.</p>
      <Link href="/" className="ui-btn ui-btn-primary rounded-xl px-4 py-2 text-sm font-bold">
        بازگشت به دستیار · Back to the assistant
      </Link>
    </section>
  );
}

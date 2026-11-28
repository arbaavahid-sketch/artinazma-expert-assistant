import type { Metadata } from "next";
import "../demo/demo.css";
import DemoProvider from "@/demo/DemoProvider";

// Root layout of the public demo build only (NEXT_PUBLIC_DEMO_MODE=1, which
// switches next.config's pageExtensions to *.demo.tsx). The real app ignores it.
export const metadata: Metadata = {
  title: "دستیار هوشمند شرکت نمونه | نسخهٔ نمایشی",
  description: "نسخهٔ نمایشی دستیار هوشمند فنی با پاسخ‌های نمونه",
  robots: { index: false, follow: false },
  icons: { icon: "/demo/icon.svg" },
};

export default function DemoRootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fa" dir="rtl" suppressHydrationWarning>
      <body>
        <DemoProvider>{children}</DemoProvider>
      </body>
    </html>
  );
}

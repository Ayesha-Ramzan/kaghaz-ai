import type { Metadata } from "next";
import { DocumentAssistant } from "@/components/DocumentAssistant";
import { SiteHeader } from "@/components/SiteHeader";
import { LanguageProvider } from "@/components/LanguageProvider";
import { t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";
import "@fontsource-variable/noto-nastaliq-urdu";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kaghaz AI",
  description: "Understand your bills in simple Urdu",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const locale = await getLocale();
  return (
    <html lang={locale} dir={locale === "ur" ? "rtl" : "ltr"}>
      <body className="flex min-h-screen flex-col bg-(--page-bg) text-stone-900 antialiased">
        <LanguageProvider initialLocale={locale}>
          <SiteHeader />
          <main className="site-width flex-1 pt-7 pb-12 sm:pt-10">{children}</main>
          <footer className="border-t border-stone-200 py-4">
            <p className="site-width text-center text-xs text-stone-600">{t(locale, "footer.storage")}</p>
          </footer>
          <DocumentAssistant />
        </LanguageProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import { Icon } from "@/components/Icon";
import { HistoryList } from "@/components/HistoryList";
import { t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";

export const metadata: Metadata = { title: "History · Kaghaz AI" };

export default async function HistoryPage() {
  const locale = await getLocale();
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header className="page-banner flex flex-wrap items-center justify-between gap-4 p-5 sm:p-7">
        <div className="flex min-w-0 items-start gap-3 sm:gap-4">
          <span className="icon-tile size-10 sm:size-12"><Icon name="history" /></span>
          <div>
            <h1 className="display-title text-4xl text-emerald-950 sm:text-5xl">{t(locale, "history.title")}</h1>
            <p className="mt-1 text-sm text-stone-600 sm:text-base">{t(locale, "history.subtitle")}</p>
          </div>
        </div>
        <Link href="/" className="control-link"><Icon name="upload" className="size-4" />{t(locale, "nav.upload")}</Link>
      </header>
      <HistoryList />
    </div>
  );
}

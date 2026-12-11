import type { Metadata } from "next";
import { HistoryList } from "@/components/HistoryList";
import { t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";

export const metadata: Metadata = { title: "History · Kaghaz AI" };

export default async function HistoryPage() {
  const locale = await getLocale();
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="display-title text-4xl text-emerald-950 sm:text-5xl">{t(locale, "history.title")}</h1>
      <p className="mt-2 mb-6 text-stone-600">{t(locale, "history.subtitle")}</p>
      <HistoryList />
    </div>
  );
}

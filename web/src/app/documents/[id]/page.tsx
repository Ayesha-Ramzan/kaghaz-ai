import { notFound } from "next/navigation";
import Link from "next/link";
import { DocumentStatus } from "@/components/DocumentStatus";
import { Icon } from "@/components/Icon";
import { SampleDocument } from "@/components/SampleDocument";
import { t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";

export default async function DocumentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (id !== "sample" && !/^\d{1,15}$/.test(id)) notFound();
  const locale = await getLocale();
  return (
    <div className={id === "sample" ? "mx-auto max-w-3xl" : undefined}>
      <Link href="/history" className="mb-4 inline-flex items-center gap-2 text-sm font-semibold text-emerald-800 hover:underline">
        <Icon name="back" className="size-4" /> {t(locale, "document.back")}
      </Link>
      {id === "sample" ? <SampleDocument locale={locale} /> : <DocumentStatus key={id} id={Number(id)} />}
    </div>
  );
}

import { explain } from "@/lib/explain";
import { DEFAULT_LOCALE, t, type Locale } from "@/lib/i18n";
import { sampleBill, sampleFindings } from "@/lib/sample";
import { BillFields, DocumentSummary } from "./BillFields";
import { Findings } from "./Findings";
import { UrduPanel } from "./UrduPanel";

export function SampleDocument({ locale = DEFAULT_LOCALE }: { locale?: Locale }) {
  return (
    <>
      <p role="note" className="rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
        <strong>{t(locale, "sample.strong")}</strong> {t(locale, "sample.note")}
      </p>
      <div className="mt-4">
        <DocumentSummary bill={sampleBill} type="electricity_bill" locale={locale} />
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="md:sticky md:top-4 md:self-start">
          {/* eslint-disable-next-line @next/next/no-img-element -- static SVG, nothing to optimise */}
          <img
            src="/sample-bill.svg"
            alt={t(locale, "sample.alt")}
            width={400}
            height={520}
            className="h-auto w-full rounded-xl border border-stone-200"
          />
        </div>
        <div className="min-w-0 space-y-4">
          <UrduPanel {...explain(sampleBill, sampleFindings, "electricity_bill")} />
          <BillFields bill={sampleBill} type="electricity_bill" locale={locale} />
          <Findings findings={sampleFindings} locale={locale} />
        </div>
      </div>
    </>
  );
}

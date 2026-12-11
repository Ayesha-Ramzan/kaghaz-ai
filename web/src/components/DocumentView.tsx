import type { ApiDocument } from "@/lib/api";
import { documentType } from "@/lib/bill";
import {
  DEFAULT_LOCALE,
  t,
  type AsMessageKey,
  type MessageKey,
  type NounMessageKey,
  type Locale,
} from "@/lib/i18n";
import { explain } from "@/lib/explain";
import { BillFields, DocumentSummary } from "./BillFields";
import { Findings } from "./Findings";
import { RentQuestions } from "./RentQuestions";
import { UrduPanel } from "./UrduPanel";

const FAILURES: Record<string, MessageKey> = {
  ocr_failed: "document.failed.ocr_failed",
  ocr_timeout: "document.failed.ocr_timeout",
  duplicate: "document.failed.duplicate",
  paperless_error: "document.failed.paperless_error",
};

/** What the API says about one real document. Never shows sample values. */
export function DocumentView({ document, locale = DEFAULT_LOCALE, paired = false }: {
  document: ApiDocument | null;
  locale?: Locale;
  paired?: boolean;
}) {
  if (!document) return <p>{t(locale, "document.reading")}</p>;
  const type = documentType(document.type);
  const summary = type && (
    <DocumentSummary bill={document.fields} type={type} status={document.status} locale={locale} />
  );
  if (document.status === "processing") {
    return <div className="space-y-3">{summary}<p>{t(locale, "document.reading")}</p></div>;
  }
  if (document.status === "failed") {
    return (
      <div className="space-y-3">
        {summary}
        <p className="text-red-800">
          {document.error === "extract_failed" && type
            ? t(locale, "document.failedAs", { type: t(locale, `document.as.${type}` as AsMessageKey) })
            : t(locale, FAILURES[document.error ?? ""] ?? "document.failed.other")}
        </p>
      </div>
    );
  }
  if (!type) return <p>{t(locale, "document.unsupported")}</p>;
  const noun = t(locale, `document.noun.${type}` as NounMessageKey);
  if (!document.fields) {
    return <div className="space-y-3">{summary}<p>{t(locale, "document.noDetails", { noun })}</p></div>;
  }
  return (
    <div className="space-y-4">
      {summary}
      {document.skipped_pages > 0 && (
        <p role="alert" className="rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
          <strong>{t(locale, "document.skippedStrong")}</strong>{" "}
          {document.skipped_pages === 1
            ? t(locale, "document.skippedOne", { noun })
            : t(locale, "document.skippedMany", { count: document.skipped_pages, noun })}
        </p>
      )}
      {(!paired || locale === "ur") && (
        <UrduPanel {...explain(document.fields, document.findings, type)} localeOverride={paired ? locale : undefined} />
      )}
      <BillFields bill={document.fields} type={type} locale={locale} />
      {document.findings.length > 0 && <Findings findings={document.findings} noun={noun} locale={locale} />}
      {document.dropped_findings > 0 && (
        <p className="rounded-lg bg-stone-100 p-3 text-sm">
          {t(locale, "document.dropped", { noun })}
        </p>
      )}
      {!paired && type === "rent_agreement" && <RentQuestions id={document.id} />}
    </div>
  );
}

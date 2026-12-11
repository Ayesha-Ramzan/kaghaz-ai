"use client";

import { errorMessage } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";
import { useDocumentStatus } from "@/lib/useDocumentStatus";
import { DocumentView } from "./DocumentView";
import { useLocale } from "./LanguageProvider";
import { RentQuestions } from "./RentQuestions";

export function DocumentStatus({ id }: { id: number }) {
  const locale = useLocale();
  const status = useDocumentStatus(id);
  const document = status?.document ?? null;
  const failure = status?.failure;

  function result(language: Locale) {
    return failure
      ? <p className="text-red-800">{errorMessage(failure.cause, language)}</p>
      : <DocumentView document={document} locale={language} paired />;
  }

  return (
    <div className="space-y-4">
      <h1 className="page-banner display-title px-5 py-4 text-3xl text-emerald-950 sm:px-7 sm:py-5 sm:text-4xl">
        {t(locale, "document.heading", { id })}
      </h1>
      <div dir="ltr" className="grid items-start gap-4 md:grid-cols-2" aria-live="polite">
        <section dir="ltr" lang="en" className="surface min-w-0 bg-white/85 p-3.5 sm:p-5">
          <h2 className="mb-3 border-b border-emerald-950/10 pb-2 font-semibold text-emerald-950">English</h2>
          {result("en")}
        </section>
        <section dir="rtl" lang="ur" className="urdu surface min-w-0 bg-white/85 p-3.5 sm:p-5">
          <h2 className="mb-3 border-b border-emerald-950/10 pb-2 font-semibold text-emerald-950">اردو</h2>
          {result("ur")}
        </section>
      </div>
      {document?.type === "rent_agreement" && document.status === "ready" && document.fields && (
        <RentQuestions key={id} id={id} />
      )}
    </div>
  );
}

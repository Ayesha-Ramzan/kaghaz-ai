"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { errorMessage } from "@/lib/api";
import type { DocumentType } from "@/lib/bill";
import { isRtl, t } from "@/lib/i18n";
import { useDocumentStatus } from "@/lib/useDocumentStatus";
import { DocumentView } from "./DocumentView";
import { Icon } from "./Icon";
import { useLocale } from "./LanguageProvider";
import { Upload } from "./Upload";

export function HomeUpload({ activeId, preferredType }: {
  activeId: number | null;
  preferredType?: DocumentType;
}) {
  const router = useRouter();
  const locale = useLocale();
  const [submittedId, setSubmittedId] = useState<number | null>(null);
  const id = submittedId ?? activeId;
  const status = useDocumentStatus(id);
  const document = status?.document;
  const failure = status?.failure;
  const failed = document?.status === "failed";
  const processing = id !== null && !failed && !failure;

  useEffect(() => {
    if (document?.status === "ready") router.replace(`/documents/${document.id}`);
  }, [document, router]);

  function showUpload(documentId: number) {
    setSubmittedId(documentId);
    const params = new URLSearchParams({ document: String(documentId) });
    if (preferredType) params.set("type", preferredType);
    window.history.replaceState(null, "", `/?${params}`);
  }

  return (
    <section dir={isRtl(locale) ? "rtl" : "ltr"} className="surface p-4 sm:p-6" aria-labelledby="upload-heading">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-emerald-900/10 pb-3">
        <h2 id="upload-heading" className="text-xl font-bold text-emerald-950">{t(locale, "home.upload")}</h2>
        <Link href="/documents/sample" className="control-link">
          {t(locale, "home.sample")} <Icon name="arrow" className="size-4" />
        </Link>
      </div>
      <Upload key={preferredType} initialType={preferredType} processing={processing} onUploaded={showUpload} />
      {failure && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-900">
        {errorMessage(failure.cause, locale)}
      </p>}
      {failed && <div role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm">
        <DocumentView document={document} locale={locale} />
      </div>}
      <p className="mt-4 border-t border-emerald-900/10 pt-3 text-xs leading-relaxed text-stone-600">{t(locale, "home.storageNote")}</p>
    </section>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { errorMessage } from "@/lib/api";
import { isRtl, t } from "@/lib/i18n";
import { useDocumentStatus } from "@/lib/useDocumentStatus";
import { DocumentView } from "./DocumentView";
import { Icon } from "./Icon";
import { useLocale } from "./LanguageProvider";
import { Upload } from "./Upload";

export function HomeUpload({ activeId }: { activeId: number | null }) {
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
    window.history.replaceState(null, "", `/?document=${documentId}`);
  }

  return (
    <section dir={isRtl(locale) ? "rtl" : "ltr"} className="surface p-4 sm:p-6" aria-labelledby="upload-heading">
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2 id="upload-heading" className="text-xl font-bold text-emerald-950">{t(locale, "home.upload")}</h2>
        <Link href="/documents/sample" className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-800 hover:underline">
          {t(locale, "home.sample")} <Icon name="arrow" className="size-4" />
        </Link>
      </div>
      <Upload processing={processing} onUploaded={showUpload} />
      {failure && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-900">
        {errorMessage(failure.cause, locale)}
      </p>}
      {failed && <div role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm">
        <DocumentView document={document} locale={locale} />
      </div>}
      <p className="mt-4 text-xs leading-relaxed text-stone-600">{t(locale, "home.storageNote")}</p>
    </section>
  );
}

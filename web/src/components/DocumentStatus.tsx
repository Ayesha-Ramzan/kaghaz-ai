"use client";

import { useEffect, useState } from "react";
import { errorMessage, getDocument, type ApiDocument } from "@/lib/api";

const FAILURES: Record<string, string> = {
  ocr_failed: "The text could not be read from this file.",
  ocr_timeout: "Reading the file took too long.",
  duplicate: "This document was already uploaded.",
  paperless_error: "Document storage had a problem.",
};

/** A real document. The API serves status only so far, so nothing else is shown. */
export function DocumentStatus({ id }: { id: number }) {
  const [document, setDocument] = useState<ApiDocument | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const next = await getDocument(id);
        if (!active) return;
        setDocument(next);
        setError(null);
        if (next.status === "processing") timer = setTimeout(poll, 3000);
      } catch (cause) {
        if (active) setError(errorMessage(cause));
      }
    }
    poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id]);

  return (
    <div className="rounded-xl border border-stone-200 bg-white p-4">
      <h1 className="font-semibold">Document {id}</h1>
      <div aria-live="polite" className="mt-2">
        {error ? (
          <p className="text-red-800">{error}</p>
        ) : !document || document.status === "processing" ? (
          <p>Reading your document…</p>
        ) : document.status === "failed" ? (
          <p className="text-red-800">
            {FAILURES[document.error ?? ""] ?? "This document could not be processed."}
          </p>
        ) : (
          <p>
            Your document is saved and its text has been read. Bill details and the Urdu explanation
            are not available yet.
          </p>
        )}
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { errorMessage, getDocument, type ApiDocument } from "@/lib/api";
import { DocumentView } from "./DocumentView";

/** Loads a real document and polls while the API is still reading it. */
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
    <div>
      <h1 className="display-title mb-4 text-3xl text-emerald-950 sm:text-4xl">Document {id}</h1>
      <div aria-live="polite">
        {error ? <p className="text-red-800">{error}</p> : <DocumentView document={document} />}
      </div>
    </div>
  );
}

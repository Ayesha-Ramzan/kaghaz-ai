"use client";

import { useEffect, useState } from "react";
import { ApiError, getDocument, type ApiDocument } from "./api";

type Status = { id: number } & (
  | { document: ApiDocument; failure?: never }
  | { document?: never; failure: { cause: unknown } }
);

export function useDocumentStatus(id: number | null) {
  const [status, setStatus] = useState<Status | null>(null);

  useEffect(() => {
    if (id === null) return;
    const documentId = id;
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;

    async function poll() {
      try {
        const document = await getDocument(documentId);
        if (!active) return;
        failures = 0;
        setStatus({ id: documentId, document });
        if (document.status === "processing") timer = setTimeout(poll, 3000);
      } catch (cause) {
        if (!active) return;
        if (cause instanceof ApiError && (cause.status === 0 || cause.status >= 500) && failures < 2) {
          failures += 1;
          timer = setTimeout(poll, 3000);
          return;
        }
        setStatus({ id: documentId, failure: { cause } });
      }
    }

    void poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id]);

  return status?.id === id ? status : null;
}

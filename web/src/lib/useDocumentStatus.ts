"use client";

import { useEffect, useState } from "react";
import { getDocument, type ApiDocument } from "./api";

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

    async function poll() {
      try {
        const document = await getDocument(documentId);
        if (!active) return;
        setStatus({ id: documentId, document });
        if (document.status === "processing") timer = setTimeout(poll, 3000);
      } catch (cause) {
        if (active) setStatus({ id: documentId, failure: { cause } });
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

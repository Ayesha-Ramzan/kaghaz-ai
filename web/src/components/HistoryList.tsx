"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, errorMessage, getDocumentPage, type DocumentPage, type HistoryEntry } from "@/lib/api";
import { DOCUMENT_TYPES, documentType, formatDate, formatMoney } from "@/lib/bill";
import { DocumentIcon, Icon } from "./Icon";

const STATUS = {
  processing: { label: "Processing", color: "bg-sky-50 text-sky-900" },
  ready: { label: "Ready", color: "bg-emerald-50 text-emerald-900" },
  failed: { label: "Failed", color: "bg-red-50 text-red-900" },
};

function HistoryRow({ entry }: { entry: HistoryEntry }) {
  const { summary } = entry;
  const type = documentType(entry.type);
  const label = type ? DOCUMENT_TYPES[type] : "Document";
  const title = summary?.title || label;
  const amountLabel = type === "rent_agreement" ? "Monthly rent" :
    type === "bank_statement" ? "Closing balance" : "Payable";
  const monthLabel = type === "bank_statement" ? "Statement" : "Bill month";
  const dateLabel = type === "rent_agreement" ? "Ends" : "Due";
  const dates = [
    summary?.billing_month && `${monthLabel} ${formatDate(summary.billing_month, { monthOnly: true })}`,
    summary?.due_date && `${dateLabel} ${formatDate(summary.due_date)}`,
  ].filter(Boolean);
  const status = STATUS[entry.status];

  return (
    <li>
      <Link href={`/documents/${entry.id}`} prefetch={false}
        className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 rounded-xl px-3 py-4 hover:bg-stone-50 focus-visible:outline-offset-[-2px] sm:gap-x-4 sm:px-5">
        <span className="row-start-1 grid size-10 place-items-center rounded-xl bg-emerald-50 text-emerald-800 sm:row-span-2 sm:size-11">
          <DocumentIcon type={type} />
        </span>
        <span className="col-start-2 row-start-1 min-w-0">
          <span className="block break-words font-semibold text-emerald-950">{title}</span>
          {title !== label && <span className="block text-xs text-stone-600">{label}</span>}
        </span>
        <span className="col-start-2 row-start-2 text-xs leading-relaxed text-stone-600 sm:text-sm">
          {dates.length ? dates.join(" · ") : `Uploaded ${formatDate(entry.created_at.slice(0, 10))}`}
        </span>
        <span className="col-start-2 row-start-3 flex min-w-0 flex-wrap items-center gap-1.5 sm:col-start-3 sm:row-start-2 sm:justify-end">
          <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${status.color}`}>{status.label}</span>
          {!!summary?.flagged && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-950">
              Please check
            </span>
          )}
        </span>
        {summary?.amount != null && (
          <span className="col-start-3 row-span-2 row-start-1 max-w-[7.5rem] text-right sm:row-span-1 sm:max-w-48">
            <span className="block break-words text-sm font-bold tabular-nums text-emerald-950 sm:text-base">
              {formatMoney(summary.amount)}
            </span>
            <span className="block text-xs text-stone-600">{amountLabel}</span>
          </span>
        )}
      </Link>
    </li>
  );
}

function historyError(error: unknown): string {
  if (error instanceof ApiError && error.status === 404) return "History is unavailable on this Kaghaz server.";
  return errorMessage(error);
}

export function HistoryList() {
  const [page, setPage] = useState<DocumentPage | null>(null);
  const [initialError, setInitialError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreError, setMoreError] = useState<string | null>(null);

  useEffect(() => {
    const request = new AbortController();
    getDocumentPage(undefined, request.signal).then(
      (result) => { if (!request.signal.aborted) setPage(result); },
      (error: unknown) => { if (!request.signal.aborted) setInitialError(historyError(error)); },
    );
    return () => request.abort();
  }, [retry]);

  async function loadMore(before: number) {
    setLoadingMore(true);
    setMoreError(null);
    try {
      const next = await getDocumentPage(before);
      setPage((current) => current && { items: [...current.items, ...next.items], next_cursor: next.next_cursor });
    } catch (error) {
      setMoreError(historyError(error));
    } finally {
      setLoadingMore(false);
    }
  }

  if (initialError) {
    return (
      <div className="surface p-6">
        <p role="alert" className="text-red-900">{initialError}</p>
        <button type="button" onClick={() => { setInitialError(null); setRetry(retry + 1); }}
          className="mt-3 font-semibold text-emerald-900 underline">Try again</button>
      </div>
    );
  }
  if (!page) return <p role="status" className="surface p-6 text-stone-600">Loading history…</p>;
  if (!page.items.length) {
    return (
      <div className="surface grid justify-items-center gap-3 p-8 text-center">
        <span className="grid size-11 place-items-center rounded-xl bg-emerald-50 text-emerald-800">
          <Icon name="history" />
        </span>
        <h2 className="text-lg font-semibold text-emerald-950">No documents yet</h2>
        <Link href="/" className="font-semibold text-emerald-800 underline">Upload a document</Link>
      </div>
    );
  }
  const cursor = page.next_cursor;
  return (
    <div className="space-y-4">
      <ul aria-label="Uploaded documents" className="surface divide-y divide-stone-200 px-1">
        {page.items.map((item) => <HistoryRow key={item.id} entry={item} />)}
      </ul>
      {moreError && <p role="alert" className="text-center text-sm text-red-900">{moreError}</p>}
      {cursor !== null && (
        <div className="text-center">
          <button type="button" disabled={loadingMore} onClick={() => void loadMore(cursor)}
            className="rounded-lg border border-emerald-800 bg-white px-5 py-2.5 text-sm font-semibold text-emerald-900 hover:bg-emerald-50 disabled:opacity-60">
            {loadingMore ? "Loading…" : "Load more"}
          </button>
        </div>
      )}
    </div>
  );
}

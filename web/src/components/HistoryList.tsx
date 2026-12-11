"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, errorMessage, getDocumentPage, type HistoryEntry } from "@/lib/api";
import {
  DOCUMENT_TYPES,
  documentType,
  formatDate,
  formatMoney,
  type DocumentType,
} from "@/lib/bill";
import { DocumentStateBadge } from "./DocumentStateBadge";
import { DocumentIcon, Icon } from "./Icon";

const TYPES: DocumentType[] = [
  "electricity_bill",
  "gas_bill",
  "rent_agreement",
  "bank_statement",
];

const SECTION_TITLES: Record<DocumentType, string> = {
  electricity_bill: "Electricity bills",
  gas_bill: "Gas bills",
  rent_agreement: "Rent agreements",
  bank_statement: "Bank statements",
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
          <DocumentStateBadge status={entry.status} />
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

interface SectionState {
  items: HistoryEntry[];
  cursor: number | null;
  error: string | null;
  loadingMore: boolean;
}

function emptySection(): SectionState {
  return { items: [], cursor: null, error: null, loadingMore: false };
}

function emptySections(): Record<DocumentType, SectionState> {
  return {
    electricity_bill: emptySection(),
    gas_bill: emptySection(),
    rent_agreement: emptySection(),
    bank_statement: emptySection(),
  };
}

function documentCount(section: SectionState): string {
  const count = section.items.length;
  return `${count}${section.cursor !== null ? "+" : ""} ${count === 1 ? "document" : "documents"}`;
}

function TryAgain({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="mt-2 text-sm font-semibold text-emerald-900 underline">
      Try again
    </button>
  );
}

export function HistoryList() {
  const [latest, setLatest] = useState<HistoryEntry[]>([]);
  const [latestError, setLatestError] = useState<string | null>(null);
  const [sections, setSections] = useState<Record<DocumentType, SectionState>>(emptySections);
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setLoading(true);
    setLatestError(null);
    setSections(emptySections());

    const load = <T,>(promise: Promise<T>, onOk: (value: T) => void, onError: (error: unknown) => void) =>
      promise.then(
        (value) => { if (!request.signal.aborted) onOk(value); },
        (error: unknown) => { if (!request.signal.aborted) onError(error); },
      );

    Promise.all([
      load(
        getDocumentPage({ limit: 2, signal: request.signal }),
        (page) => setLatest(page.items),
        (error) => setLatestError(historyError(error)),
      ),
      ...TYPES.map((type) => load(
        getDocumentPage({ type, limit: 5, signal: request.signal }),
        (page) => setSections((current) => ({
          ...current,
          [type]: { ...current[type], items: page.items, cursor: page.next_cursor },
        })),
        (error) => setSections((current) => ({
          ...current,
          [type]: { ...current[type], error: historyError(error) },
        })),
      )),
    ]).finally(() => {
      if (!request.signal.aborted) setLoading(false);
    });

    return () => request.abort();
  }, [retry]);

  async function loadMore(type: DocumentType) {
    const current = sections[type];
    if (current.cursor === null) return;
    setSections((state) => ({
      ...state,
      [type]: { ...state[type], loadingMore: true, error: null },
    }));
    try {
      const next = await getDocumentPage({ before: current.cursor, type, limit: 5 });
      setSections((state) => ({
        ...state,
        [type]: {
          items: [...state[type].items, ...next.items],
          cursor: next.next_cursor,
          error: null,
          loadingMore: false,
        },
      }));
    } catch (error) {
      setSections((state) => ({
        ...state,
        [type]: { ...state[type], loadingMore: false, error: historyError(error) },
      }));
    }
  }

  if (loading) return <p role="status" className="surface p-6 text-stone-600">Loading history…</p>;

  const latestType = latest.length ? documentType(latest[0].type) : null;
  const ordered = latestType ? [latestType, ...TYPES.filter((type) => type !== latestType)] : TYPES;
  const visible = ordered.filter((type) => sections[type].items.length > 0 || sections[type].error);
  const allFailed = latestError !== null && TYPES.every((type) => sections[type].error !== null);

  if (!latest.length && !visible.length && !allFailed) {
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

  if (allFailed) {
    return (
      <div className="surface p-6">
        <p role="alert" className="text-red-900">{latestError}</p>
        <TryAgain onClick={() => setRetry(retry + 1)} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {(latest.length > 0 || latestError) && (
        <section aria-labelledby="latest-heading">
          <div className="mb-3 flex items-baseline justify-between gap-3">
            <h2 id="latest-heading" className="text-xl font-bold text-emerald-950">Latest</h2>
            <span className="text-xs font-medium text-stone-600">Newest uploads</span>
          </div>
          {latestError ? (
            <div className="surface p-6">
              <p role="alert" className="text-red-900">{latestError}</p>
              <TryAgain onClick={() => setRetry(retry + 1)} />
            </div>
          ) : (
            <ul aria-label="Latest documents" className="surface divide-y divide-stone-200 px-1">
              {latest.map((item) => <HistoryRow key={item.id} entry={item} />)}
            </ul>
          )}
        </section>
      )}

      {visible.map((type) => {
        const section = sections[type];
        return (
          <section key={type} aria-labelledby={`${type}-heading`} className="border-t border-stone-200 pt-6">
            <div className="mb-3 flex items-baseline justify-between gap-3">
              <h2 id={`${type}-heading`} className="flex items-center gap-2 text-xl font-bold text-emerald-950">
                <span className="grid size-8 place-items-center rounded-lg bg-emerald-50 text-emerald-800">
                  <DocumentIcon type={type} />
                </span>
                {SECTION_TITLES[type]}
              </h2>
              <span className="shrink-0 text-xs font-medium text-stone-600">{documentCount(section)}</span>
            </div>
            {section.error ? (
              <div className="surface p-6">
                <p role="alert" className="text-red-900">{section.error}</p>
                <TryAgain onClick={() => setRetry(retry + 1)} />
              </div>
            ) : (
              <ul aria-label={SECTION_TITLES[type]} className="surface divide-y divide-stone-200 px-1">
                {section.items.map((item) => <HistoryRow key={item.id} entry={item} />)}
              </ul>
            )}
            {section.cursor !== null && !section.error && (
              <div className="mt-3 text-center">
                <button type="button" disabled={section.loadingMore} onClick={() => void loadMore(type)}
                  className="rounded-lg border border-emerald-800 bg-white px-5 py-2.5 text-sm font-semibold text-emerald-900 hover:bg-emerald-50 disabled:opacity-60">
                  {section.loadingMore ? "Loading…" : "Load more"}
                </button>
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}

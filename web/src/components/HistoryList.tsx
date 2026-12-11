"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError, errorKey, getDocumentPage, type HistoryEntry } from "@/lib/api";
import {
  documentType,
  formatDate,
  formatMoney,
  type DocumentType,
} from "@/lib/bill";
import { sectionLabel, typeLabel, type MessageKey } from "@/lib/i18n";
import { DocumentStateBadge } from "./DocumentStateBadge";
import { DocumentIcon, Icon } from "./Icon";
import { useLocale, useTranslate } from "./LanguageProvider";

const TYPES: DocumentType[] = [
  "electricity_bill",
  "gas_bill",
  "rent_agreement",
  "bank_statement",
];

function HistoryRow({ entry }: { entry: HistoryEntry }) {
  const locale = useLocale();
  const translate = useTranslate();
  const { summary } = entry;
  const type = documentType(entry.type);
  const label = type ? typeLabel(locale, type) : translate("history.document");
  const title = summary?.title || label;
  const amountLabel = type === "rent_agreement" ? translate("history.monthlyRent") :
    type === "bank_statement" ? translate("history.closingBalance") : translate("history.amountPayable");
  const monthLabel = type === "bank_statement" ? translate("history.statement") : translate("history.billMonth");
  const dateLabel = type === "rent_agreement" ? translate("history.ends") : translate("history.due");
  // Dates stay left-to-right inside an Urdu sentence.
  const dates: ReactNode[] = [];
  if (summary?.billing_month) {
    dates.push(
      <span key="month">
        {monthLabel} <bdi dir="ltr">{formatDate(summary.billing_month, { monthOnly: true })}</bdi>
      </span>,
    );
  }
  if (summary?.due_date) {
    dates.push(
      <span key="due">
        {dateLabel} <bdi dir="ltr">{formatDate(summary.due_date)}</bdi>
      </span>,
    );
  }

  return (
    <li>
      <Link href={`/documents/${entry.id}`} prefetch={false}
        className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 rounded-xl px-3 py-4 transition-colors hover:bg-emerald-50/75 focus-visible:outline-offset-[-2px] sm:gap-x-4 sm:px-5">
        <span className="row-start-1 grid size-10 place-items-center rounded-xl bg-emerald-50 text-emerald-800 sm:row-span-2 sm:size-11">
          <DocumentIcon type={type} />
        </span>
        <span className="col-start-2 row-start-1 min-w-0">
          <span className="block break-words font-semibold text-emerald-950">{title}</span>
          {title !== label && <span className="block text-xs text-stone-600">{label}</span>}
        </span>
        <span className="col-start-2 row-start-2 text-xs leading-relaxed text-stone-600 sm:text-sm">
          {dates.length
            ? dates.map((node, index) => (
                <span key={index}>{index > 0 && " · "}{node}</span>
              ))
            : translate("history.uploaded", {
                date: formatDate(entry.created_at.slice(0, 10)),
              })}
        </span>
        <span className="col-start-2 row-start-3 flex min-w-0 flex-wrap items-center gap-1.5 sm:col-start-3 sm:row-start-2 sm:justify-end">
          <DocumentStateBadge status={entry.status} />
          {!!summary?.flagged && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-950">
              {translate("history.pleaseCheck")}
            </span>
          )}
        </span>
        {summary?.amount != null && (
          <span className="col-start-3 row-span-2 row-start-1 max-w-[7.5rem] text-end sm:row-span-1 sm:max-w-48">
            <bdi dir="ltr" className="block break-words text-sm font-bold tabular-nums text-emerald-950 sm:text-base">
              {formatMoney(summary.amount)}
            </bdi>
            <span className="block text-xs text-stone-600">{amountLabel}</span>
          </span>
        )}
      </Link>
    </li>
  );
}

function historyError(error: unknown): MessageKey {
  if (error instanceof ApiError && error.status === 404) return "history.unavailable";
  return errorKey(error);
}

interface SectionState {
  items: HistoryEntry[];
  cursor: number | null;
  error: MessageKey | null;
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

function documentCount(section: SectionState, translate: (key: "history.countOne" | "history.countMany", values?: Record<string, string | number>) => string): string {
  const count = `${section.items.length}${section.cursor !== null ? "+" : ""}`;
  return translate(section.items.length === 1 && section.cursor === null ? "history.countOne" : "history.countMany", { count });
}

function TryAgain({ onClick }: { onClick: () => void }) {
  const translate = useTranslate();
  return (
    <button type="button" onClick={onClick} className="mt-2 text-sm font-semibold text-emerald-900 underline">
      {translate("history.tryAgain")}
    </button>
  );
}

export function HistoryList() {
  const locale = useLocale();
  const translate = useTranslate();
  const [latest, setLatest] = useState<HistoryEntry[]>([]);
  const [latestError, setLatestError] = useState<MessageKey | null>(null);
  const [sections, setSections] = useState<Record<DocumentType, SectionState>>(emptySections);
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    setLoading(true);
    setLatestError(null);
    setLatest([]);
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
    if (current.cursor === null || current.loadingMore) return;
    setSections((state) => ({
      ...state,
      [type]: { ...state[type], loadingMore: true, error: null },
    }));
    try {
      const next = await getDocumentPage({ before: current.cursor, type, limit: 5 });
      setSections((state) => {
        const prior = state[type].items;
        const existing = new Set(prior.map(({ id }) => id));
        return {
          ...state,
          [type]: {
            items: [...prior, ...next.items.filter(({ id }) => !existing.has(id))],
            cursor: next.next_cursor,
            error: null,
            loadingMore: false,
          },
        };
      });
    } catch (error) {
      setSections((state) => ({
        ...state,
        [type]: { ...state[type], loadingMore: false, error: historyError(error) },
      }));
    }
  }

  if (loading) return <p role="status" className="surface p-6 text-stone-600">{translate("history.loading")}</p>;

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
        <h2 className="text-lg font-semibold text-emerald-950">{translate("history.emptyTitle")}</h2>
        <Link href="/" className="font-semibold text-emerald-800 underline">{translate("history.emptyLink")}</Link>
      </div>
    );
  }

  if (allFailed) {
    return (
      <div className="surface p-6">
        <p role="alert" className="text-red-900">{translate(latestError)}</p>
        <TryAgain onClick={() => setRetry(retry + 1)} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {(latest.length > 0 || latestError) && (
        <section aria-labelledby="latest-heading">
          <div className="mb-3 flex items-baseline justify-between gap-3">
            <h2 id="latest-heading" className="text-xl font-bold text-emerald-950">{translate("history.latest")}</h2>
            <span className="text-xs font-medium text-stone-600">{translate("history.newestUploads")}</span>
          </div>
          {latestError ? (
            <div className="surface p-6">
              <p role="alert" className="text-red-900">{translate(latestError)}</p>
              <TryAgain onClick={() => setRetry(retry + 1)} />
            </div>
          ) : (
            <ul aria-label={translate("history.latest")} className="surface divide-y divide-stone-200 px-1">
              {latest.map((item) => <HistoryRow key={item.id} entry={item} />)}
            </ul>
          )}
        </section>
      )}

      {visible.map((type) => {
        const section = sections[type];
        return (
          <section key={type} aria-labelledby={`${type}-heading`} className="border-t border-emerald-950/10 pt-6">
            <div className="mb-3 flex items-baseline justify-between gap-3">
              <h2 id={`${type}-heading`} className="flex items-center gap-2 text-xl font-bold text-emerald-950">
                <span className="grid size-8 place-items-center rounded-lg bg-emerald-50 text-emerald-800">
                  <DocumentIcon type={type} />
                </span>
                {sectionLabel(locale, type)}
              </h2>
              <span className="shrink-0 rounded-full bg-emerald-100/65 px-2.5 py-1 text-xs font-medium text-emerald-950">{documentCount(section, translate)}</span>
            </div>
            {section.error ? (
              <div className="surface p-6">
                <p role="alert" className="text-red-900">{translate(section.error)}</p>
                <TryAgain onClick={() => setRetry(retry + 1)} />
              </div>
            ) : (
              <ul aria-label={sectionLabel(locale, type)} className="surface divide-y divide-stone-200 px-1">
                {section.items.map((item) => <HistoryRow key={item.id} entry={item} />)}
              </ul>
            )}
            {section.cursor !== null && !section.error && (
              <div className="mt-3 text-center">
                <button type="button" disabled={section.loadingMore} onClick={() => void loadMore(type)}
                  className="rounded-lg border border-emerald-800 bg-white px-5 py-2.5 text-sm font-semibold text-emerald-900 hover:bg-emerald-50 disabled:opacity-60">
                  {section.loadingMore ? translate("history.loadingMore") : translate("history.loadMore")}
                </button>
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}

import {
  displayValue,
  TYPE_FIELDS,
  type Bill,
  type BillFieldName,
  type DocumentType,
} from "@/lib/bill";
import type { DocumentStatus } from "@/lib/api";
import { DEFAULT_LOCALE, fieldLabel, t, typeLabel, type Locale } from "@/lib/i18n";
import { DocumentStateBadge } from "./DocumentStateBadge";
import { DocumentIcon } from "./Icon";

const PROMINENT: Record<DocumentType, BillFieldName[]> = {
  electricity_bill: ["due_date", "amount_within_due_date"],
  gas_bill: ["due_date", "amount_within_due_date"],
  rent_agreement: ["end_date", "rent_amount"],
  bank_statement: ["end_date", "closing_balance"],
};

function Value({ bill, name, big, locale }: {
  bill: Bill;
  name: BillFieldName;
  big?: boolean;
  locale: Locale;
}) {
  const { value = null, evidence, missing_reason, not_printed } = bill[name] ?? {};
  if (not_printed) return <p className="text-sm text-stone-600">{t(locale, "value.notPrinted")}</p>;
  if (value === null) {
    return (
      <p className="text-sm text-amber-800">
        {t(locale, "value.notRead", { reason: missing_reason ?? "" })}
      </p>
    );
  }
  return (
    <>
      <p className={`break-words ${big ? "text-xl font-bold" : "font-medium"}`}>
        <bdi dir="ltr">{displayValue(name, value)}</bdi>
      </p>
      {evidence && (
        <p className="text-xs break-words text-stone-500">
          {t(locale, "value.pageLabel", { page: evidence.page })}{" "}
          <bdi dir="auto">“{evidence.quote}”</bdi>
        </p>
      )}
    </>
  );
}

export function DocumentSummary({ bill, type, status = "ready", locale = DEFAULT_LOCALE }: {
  bill: Bill | null;
  type: DocumentType;
  status?: DocumentStatus;
  locale?: Locale;
}) {
  const provider = type === "bank_statement" ? bill?.bank_name : bill?.company;
  const label = typeLabel(locale, type);
  const title = provider?.evidence && provider.value ? provider.value : label;
  return (
    <section className="surface overflow-hidden" aria-label={t(locale, "summary.aria")}>
      <div className="flex items-center gap-3 bg-emerald-950 px-4 py-4 text-white sm:px-6">
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/15">
          <DocumentIcon type={type} />
        </span>
        <div className="min-w-0 flex-1">
          {title !== label && <p className="text-xs text-emerald-100">{label}</p>}
          <h2 className="break-words text-lg font-semibold">{title}</h2>
        </div>
        <DocumentStateBadge status={status} />
      </div>
      {bill && <dl className="grid grid-cols-2 divide-x divide-stone-200">
        {PROMINENT[type].map((name) => (
          <div key={name} className="min-w-0 space-y-1 p-4 sm:p-6">
            <dt className="text-xs font-semibold text-stone-600">{fieldLabel(locale, name)}</dt>
            <dd className="text-emerald-950"><Value bill={bill} name={name} big locale={locale} /></dd>
          </div>
        ))}
      </dl>}
    </section>
  );
}

export function BillFields({ bill, type, locale = DEFAULT_LOCALE }: {
  bill: Bill;
  type: DocumentType;
  locale?: Locale;
}) {
  const rest = TYPE_FIELDS[type].filter((name) => !PROMINENT[type].includes(name));
  return (
    <section className="surface overflow-hidden">
      <h2 className="border-b border-stone-200 px-4 py-3 text-lg font-semibold text-emerald-950">{t(locale, "details.heading")}</h2>
      <dl className="grid divide-y divide-stone-200 sm:grid-cols-2">
        {rest.map((name) => (
          <div key={name} className="min-w-0 space-y-1 px-4 py-3 sm:border-b sm:odd:border-r sm:border-stone-200">
            <dt className="text-xs font-medium text-stone-600">{fieldLabel(locale, name)}</dt>
            <dd>
              <Value bill={bill} name={name} locale={locale} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

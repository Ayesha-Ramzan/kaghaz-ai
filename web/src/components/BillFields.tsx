import {
  displayValue,
  FIELD_LABELS,
  DOCUMENT_TYPES,
  TYPE_FIELDS,
  type Bill,
  type BillFieldName,
  type DocumentType,
} from "@/lib/bill";
import { DocumentIcon } from "./Icon";

const PROMINENT: Record<DocumentType, BillFieldName[]> = {
  electricity_bill: ["due_date", "amount_within_due_date"],
  gas_bill: ["due_date", "amount_within_due_date"],
  rent_agreement: ["end_date", "rent_amount"],
  bank_statement: ["end_date", "closing_balance"],
};

function Value({ bill, name, big }: { bill: Bill; name: BillFieldName; big?: boolean }) {
  const { value = null, evidence, missing_reason, not_printed } = bill[name] ?? {};
  if (not_printed) return <p className="text-sm text-stone-600">Not on this bill</p>;
  if (value === null) {
    return <p className="text-sm text-amber-800">Not read: {missing_reason}</p>;
  }
  return (
    <>
      <p className={`break-words ${big ? "text-xl font-bold" : "font-medium"}`}>{displayValue(name, value)}</p>
      {evidence && (
        <p className="text-xs break-words text-stone-500">
          Page {evidence.page}: “{evidence.quote}”
        </p>
      )}
    </>
  );
}

export function DocumentSummary({ bill, type }: { bill: Bill; type: DocumentType }) {
  return (
    <section className="surface overflow-hidden" aria-label="Document summary">
      <div className="flex items-center gap-3 bg-emerald-950 px-4 py-4 text-white sm:px-6">
        <span className="grid size-10 place-items-center rounded-xl bg-white/15">
          <DocumentIcon type={type} />
        </span>
        <h2 className="text-lg font-semibold">{DOCUMENT_TYPES[type]}</h2>
      </div>
      <dl className="grid grid-cols-2 divide-x divide-stone-200">
        {PROMINENT[type].map((name) => (
          <div key={name} className="min-w-0 space-y-1 p-4 sm:p-6">
            <dt className="text-xs font-semibold text-stone-600">{FIELD_LABELS[name]}</dt>
            <dd className="text-emerald-950"><Value bill={bill} name={name} big /></dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function BillFields({ bill, type }: { bill: Bill; type: DocumentType }) {
  const rest = TYPE_FIELDS[type].filter((name) => !PROMINENT[type].includes(name));
  return (
    <section className="surface overflow-hidden">
      <h2 className="border-b border-stone-200 px-4 py-3 text-lg font-semibold text-emerald-950">Document details</h2>
      <dl className="grid divide-y divide-stone-200 sm:grid-cols-2">
        {rest.map((name) => (
          <div key={name} className="min-w-0 space-y-1 px-4 py-3 sm:border-b sm:odd:border-r sm:border-stone-200">
            <dt className="text-xs font-medium text-stone-600">{FIELD_LABELS[name]}</dt>
            <dd>
              <Value bill={bill} name={name} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

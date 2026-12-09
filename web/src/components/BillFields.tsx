import { displayValue, FIELD_LABELS, fieldsFor, type Bill, type BillFieldName } from "@/lib/bill";

const PROMINENT: Record<string, BillFieldName[]> = {
  electricity_bill: ["due_date", "amount_within_due_date"],
  gas_bill: ["due_date", "amount_within_due_date"],
  rent_agreement: ["rent_amount", "end_date"],
  bank_statement: ["opening_balance", "closing_balance"],
};

function Value({ bill, name, big }: { bill: Bill; name: BillFieldName; big?: boolean }) {
  const field = bill[name];
  if (!field) return null;
  const { value, evidence, missing_reason, not_printed } = field;
  if (not_printed) return <p className="text-sm text-stone-600">Not printed on the bill</p>;
  if (value === null) {
    return <p className="text-sm text-amber-800">Not read: {missing_reason}</p>;
  }
  return (
    <>
      <p className={big ? "text-xl font-bold break-words" : "font-medium break-words"}>{displayValue(name, value)}</p>
      {evidence && (
        <p className="text-xs break-words text-stone-500">
          Page {evidence.page}: “{evidence.quote}”
        </p>
      )}
    </>
  );
}

export function BillFields({ bill, type }: { bill: Bill; type?: string | null }) {
  const prominent = PROMINENT[type ?? ""] ?? PROMINENT.electricity_bill;
  const rest = fieldsFor(type).filter(
    (name) => !prominent.includes(name),
  );
  return (
    <section>
      <div className="grid grid-cols-2 gap-3">
        {prominent.map((name) => (
          <div key={name} className="rounded-xl border-2 border-emerald-700 bg-white p-3">
            <h2 className="text-xs font-semibold text-stone-600 uppercase">{FIELD_LABELS[name]}</h2>
            <Value bill={bill} name={name} big />
          </div>
        ))}
      </div>
      <dl className="mt-3 divide-y divide-stone-200 rounded-xl border border-stone-200 bg-white">
        {rest.map((name) => (
          <div key={name} className="px-3 py-2">
            <dt className="text-xs text-stone-500">{FIELD_LABELS[name]}</dt>
            <dd>
              <Value bill={bill} name={name} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

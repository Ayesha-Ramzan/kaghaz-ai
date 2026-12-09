import Link from "next/link";
import { displayValue, FIELD_LABELS, type BillFieldName, type Finding } from "@/lib/bill";

const VERDICTS = {
  flagged: { label: "Looks wrong", style: "border-red-300 bg-red-50 text-red-900" },
  review: { label: "Worth checking", style: "border-amber-300 bg-amber-50 text-amber-900" },
  unsure: { label: "Unsure", style: "border-amber-300 bg-amber-50 text-amber-900" },
  ok: { label: "Adds up", style: "border-emerald-300 bg-emerald-50 text-emerald-900" },
};

function fieldLabel(name: string): string {
  return Object.hasOwn(FIELD_LABELS, name) ? FIELD_LABELS[name as BillFieldName] : name;
}

export function Findings({ findings }: { findings: Finding[] }) {
  return (
    <section>
      <h2 className="font-semibold">Ghalat charge? What we checked</h2>
      <ul className="mt-2 space-y-3">
        {findings.map(({ code, status, severity, title, confidence, evidence }) => {
          const verdict = VERDICTS[status === "flagged" && severity !== "problem" ? "review" : status];
          const { arithmetic, items, missing_fields, not_printed_fields = [] } = evidence;
          return (
            <li key={code} className={`rounded-xl border p-4 ${verdict.style}`}>
              <p className="text-xs font-bold uppercase">{verdict.label} · {confidence} confidence</p>
              <h3 className="mt-1 font-semibold">{title}</h3>
              {arithmetic && (
                <p className="mt-2 rounded bg-white/70 p-2 font-mono text-xs break-words">{arithmetic}</p>
              )}
              {missing_fields.length > 0 && (
                <p className="mt-2 text-sm">Could not read {missing_fields.map(fieldLabel).join(", ")}.</p>
              )}
              {not_printed_fields.length > 0 && (
                <p className="mt-2 text-sm">Treated as zero because these lines were absent: {not_printed_fields.map(fieldLabel).join(", ")}.</p>
              )}
              {items.length > 0 && (
                <details className="mt-2 text-sm">
                  <summary className="cursor-pointer py-1">Evidence from the bill</summary>
                  <ul className="mt-1 space-y-1">
                    {items.map(({ field, value, page, quote, document_id }, index) => (
                      <li key={`${field}-${document_id ?? "current"}-${index}`} className="break-words">
                        {fieldLabel(field)} <strong>{displayValue(field as BillFieldName, value)}</strong>
                        {` · page ${page} · “${quote}”`}
                        {document_id && (
                          <Link href={`/documents/${document_id}`} className="ml-2 underline">
                            Previous bill
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

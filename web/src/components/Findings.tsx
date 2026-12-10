import { displayValue, FIELD_LABELS, type BillFieldName, type Finding } from "@/lib/bill";

const STATUSES = {
  flagged: { badge: "Please check", style: "border-2 border-amber-500 bg-amber-50" },
  unsure: { badge: "Could not check", style: "border border-dashed border-stone-400 bg-stone-100" },
  ok: { badge: "OK", style: "border border-emerald-200 bg-white" },
};
const STATUS_ORDER = ["flagged", "unsure", "ok"];
const SEVERITY_ORDER = ["problem", "warning", "info"];

const label = (name: string) => FIELD_LABELS[name as BillFieldName] ?? name;

function sorted(findings: Finding[]): Finding[] {
  return [...findings].sort(
    (a, b) =>
      STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status) ||
      SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity),
  );
}

export function Findings({ findings }: { findings: Finding[] }) {
  return (
    <section>
      <h2 className="font-semibold">Ghalat charge? What we checked</h2>
      <ul className="mt-2 space-y-3">
        {sorted(findings).map(({ code, status, confidence, title, evidence }, index) => (
          <li key={`${code}-${index}`} className={`rounded-xl p-4 ${STATUSES[status].style}`}>
            <p className="text-xs font-bold uppercase">
              {STATUSES[status].badge} · {confidence} confidence
            </p>
            <h3 className="mt-1 font-semibold">{title}</h3>
            {status === "unsure" && (
              <p className="mt-1 text-sm">
                This could not be checked, so it is not confirmed as correct.
              </p>
            )}
            {evidence.missing_fields.length > 0 && (
              <p className="mt-1 text-sm">
                Not read from the bill: {evidence.missing_fields.map(label).join(", ")}
              </p>
            )}
            {evidence.not_printed_fields.length > 0 && (
              <p className="mt-1 text-sm">
                Not on this bill (counted as 0): {evidence.not_printed_fields.map(label).join(", ")}
              </p>
            )}
            {evidence.arithmetic && (
              <p className="mt-2 rounded bg-white/70 p-2 font-mono text-xs break-words">
                {evidence.arithmetic}
              </p>
            )}
            {evidence.items.length > 0 && (
              <ul className="mt-2 space-y-1 text-sm">
                {evidence.items.map(({ field, value, page, quote }) => (
                  <li key={field} className="break-words">
                    {FIELD_LABELS[field]}: <strong>{displayValue(field, value)}</strong>
                    <span className="text-stone-500">
                      {" "}
                      — page {page}: “{quote}”
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

import Link from "next/link";
import { displayValue, FIELD_LABELS, type Finding } from "@/lib/bill";
import { DEFAULT_LOCALE, fieldLabel, t, type Locale, type MessageKey } from "@/lib/i18n";

const STATUSES = {
  flagged: { key: "findings.status.flagged", style: "border-2 border-amber-500 bg-amber-50" },
  unsure: { key: "findings.status.unsure", style: "border border-dashed border-stone-400 bg-stone-100" },
  ok: { key: "findings.status.ok", style: "border border-emerald-200 bg-white" },
} as const;
const STATUS_ORDER = ["flagged", "unsure", "ok"];
const SEVERITY_ORDER = ["problem", "warning", "info"];

/** Names the checks use for things that are not bill fields. */
const OTHER_NAMES: Record<string, MessageKey> = {
  fee_lines: "other.fee_lines",
  debit_lines: "other.debit_lines",
};

function label(name: string, locale: Locale): string {
  if (name.startsWith("previous.")) {
    return t(locale, "findings.previous", { field: label(name.slice(9), locale) });
  }
  if (Object.hasOwn(FIELD_LABELS, name)) return fieldLabel(locale, name);
  return Object.hasOwn(OTHER_NAMES, name) ? t(locale, OTHER_NAMES[name]) : name;
}

function sorted(findings: Finding[]): Finding[] {
  return [...findings].sort(
    (a, b) =>
      STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status) ||
      SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity),
  );
}

export function Findings({ findings, noun = "bill", locale = DEFAULT_LOCALE }: {
  findings: Finding[];
  noun?: string;
  locale?: Locale;
}) {
  return (
    <section>
      <h2 className="font-semibold">{t(locale, "findings.heading")}</h2>
      <ul className="mt-2 space-y-3">
        {sorted(findings).map(({ code, status, confidence, title, evidence }, index) => (
          <li key={`${code}-${index}`} className={`rounded-xl p-4 ${STATUSES[status].style}`}>
            <p className="text-xs font-bold uppercase">
              {t(locale, STATUSES[status].key)} ·{" "}
              {t(locale, "findings.confidence", {
                level: t(locale, `confidence.${confidence}` as MessageKey),
              })}
            </p>
            <h3 className="mt-1 font-semibold">{title}</h3>
            {status === "unsure" && (
              <p className="mt-1 text-sm">{t(locale, "findings.unsure")}</p>
            )}
            {evidence.missing_fields.length > 0 && (
              <p className="mt-1 text-sm">
                {t(locale, "findings.missing", {
                  noun,
                  fields: evidence.missing_fields.map((name) => label(name, locale)).join(", "),
                })}
              </p>
            )}
            {evidence.not_printed_fields.length > 0 && (
              <p className="mt-1 text-sm">
                {t(locale, "findings.notPrinted", {
                  fields: evidence.not_printed_fields.map((name) => label(name, locale)).join(", "),
                })}
              </p>
            )}
            {evidence.arithmetic && (
              <p dir="ltr" className="mt-2 rounded bg-white/70 p-2 font-mono text-xs break-words">
                {evidence.arithmetic}
              </p>
            )}
            {evidence.items.length > 0 && (
              <ul className="mt-2 space-y-1 text-sm">
                {evidence.items.map(({ field, value, page, quote, document_id }, row) => (
                  <li key={row} className="break-words">
                    {document_id !== undefined && (
                      <Link href={`/documents/${document_id}`} className="underline">
                        {t(locale, "findings.earlier")} ·{" "}
                      </Link>
                    )}
                    {fieldLabel(locale, field)}: <strong>{displayValue(field, value)}</strong>
                    <span className="text-stone-500">
                      {" "}
                      — {t(locale, "findings.pageLabel", { page })}{" "}
                      <bdi dir="auto">“{quote}”</bdi>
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

import { displayValue, FIELD_LABELS, type Bill, type Finding } from "@/lib/bill";

const VERDICTS = {
  problem: { label: "Looks wrong", style: "border-red-300 bg-red-50 text-red-900" },
  unsure: { label: "Unsure", style: "border-amber-300 bg-amber-50 text-amber-900" },
  consistent: { label: "Adds up", style: "border-emerald-300 bg-emerald-50 text-emerald-900" },
};

export function Findings({ findings, bill }: { findings: Finding[]; bill: Bill }) {
  return (
    <section>
      <h2 className="font-semibold">Ghalat charge? What we checked</h2>
      <ul className="mt-2 space-y-3">
        {findings.map((finding) => (
          <li key={finding.id} className={`rounded-xl border p-4 ${VERDICTS[finding.verdict].style}`}>
            <p className="text-xs font-bold uppercase">
              {VERDICTS[finding.verdict].label} · {finding.confidence} confidence
            </p>
            <h3 className="mt-1 font-semibold">{finding.title}</h3>
            <p className="mt-1 text-sm">{finding.detail}</p>
            <p className="mt-2 rounded bg-white/70 p-2 font-mono text-xs break-words">
              {finding.arithmetic}
            </p>
            <details className="mt-2 text-sm">
              <summary className="cursor-pointer py-1">Evidence from the bill</summary>
              <ul className="mt-1 space-y-1">
                {finding.evidence.map((name) => {
                  const { value, evidence, missing_reason } = bill[name];
                  return (
                    <li key={name} className="break-words">
                      {FIELD_LABELS[name]}:{" "}
                      <strong>
                        {value === null ? `not read (${missing_reason})` : displayValue(name, value)}
                      </strong>
                      {evidence && ` — page ${evidence.page}: “${evidence.quote}”`}
                    </li>
                  );
                })}
              </ul>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

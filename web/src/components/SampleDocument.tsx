import { explain } from "@/lib/explain";
import { sampleBill, sampleFindings } from "@/lib/sample";
import { BillFields, DocumentSummary } from "./BillFields";
import { Findings } from "./Findings";
import { UrduPanel } from "./UrduPanel";

export function SampleDocument() {
  return (
    <>
      <p role="note" className="rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
        <strong>Sample data.</strong> This is an invented bill to show how results will look. It is
        not your document.
      </p>
      <div className="mt-4">
        <DocumentSummary bill={sampleBill} type="electricity_bill" />
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="md:sticky md:top-4 md:self-start">
          {/* eslint-disable-next-line @next/next/no-img-element -- static SVG, nothing to optimise */}
          <img
            src="/sample-bill.svg"
            alt="Sample electricity bill"
            width={400}
            height={520}
            className="h-auto w-full rounded-xl border border-stone-200"
          />
        </div>
        <div className="min-w-0 space-y-4">
          <UrduPanel {...explain(sampleBill, sampleFindings, "electricity_bill")} />
          <BillFields bill={sampleBill} type="electricity_bill" />
          <Findings findings={sampleFindings} />
        </div>
      </div>
    </>
  );
}

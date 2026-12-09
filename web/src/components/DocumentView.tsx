import type { ApiDocument } from "@/lib/api";
import { explainBill } from "@/lib/explain";
import { BillFields } from "./BillFields";
import { Findings } from "./Findings";
import { RentQuestions } from "./RentQuestions";
import { UrduPanel } from "./UrduPanel";

const FAILURES: Record<string, string> = {
  ocr_failed: "The text could not be read from this file.",
  ocr_timeout: "Reading the file took too long.",
  duplicate: "This document was already uploaded.",
  paperless_error: "Document storage had a problem.",
  extract_failed: "This document could not be read as an electricity bill.",
};
const READ_FAILURE: Record<string, string> = {
  gas_bill: "This document could not be read as a gas bill.",
  rent_agreement: "This document could not be read as a rent agreement.",
  bank_statement: "This document could not be read as a PKR bank statement.",
};

/** What the API says about one real document. Never shows sample values. */
export function DocumentView({ document }: { document: ApiDocument | null }) {
  if (!document || document.status === "processing") return <p>Reading your document…</p>;
  if (document.status === "failed") {
    return (
      <p className="text-red-800">
        {document.error === "extract_failed"
          ? READ_FAILURE[document.type ?? ""] ?? FAILURES.extract_failed
          : FAILURES[document.error ?? ""] ?? "This document could not be processed."}
      </p>
    );
  }
  if (!document.fields) {
    const details = document.type === "rent_agreement" || document.type === "bank_statement" ? "document details" : "bill details";
    return <p>Your document is saved, but it has no {details}.</p>;
  }
  const explanation = explainBill(document.fields, document.findings, document.type);
  return (
    <div className="space-y-4">
      {document.skipped_pages > 0 && (
        <p role="alert" className="rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
          <strong>Some pages were not read.</strong> {document.skipped_pages} page
          {document.skipped_pages === 1 ? " of this PDF was" : "s of this PDF were"} not read, so
          amounts may be missing. Check the bill itself.
        </p>
      )}
      <BillFields bill={document.fields} type={document.type} />
      {explanation.paragraphs.length > 0 && <UrduPanel {...explanation} />}
      {document.findings.length > 0 && <Findings findings={document.findings} />}
      {document.type === "rent_agreement" && <RentQuestions id={document.id} />}
    </div>
  );
}

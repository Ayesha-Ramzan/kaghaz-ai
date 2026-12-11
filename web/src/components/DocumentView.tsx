import type { ApiDocument } from "@/lib/api";
import { documentType, type DocumentType } from "@/lib/bill";
import { explain } from "@/lib/explain";
import { BillFields, DocumentSummary } from "./BillFields";
import { Findings } from "./Findings";
import { RentQuestions } from "./RentQuestions";
import { UrduPanel } from "./UrduPanel";

const FAILURES: Record<string, string> = {
  ocr_failed: "The text could not be read from this file.",
  ocr_timeout: "Reading the file took too long.",
  duplicate: "This document was already uploaded.",
  paperless_error: "Document storage had a problem.",
};

const TYPES: Record<DocumentType, { noun: string; as: string }> = {
  electricity_bill: { noun: "bill", as: "an electricity bill" },
  gas_bill: { noun: "bill", as: "a gas bill" },
  rent_agreement: { noun: "agreement", as: "a rent agreement" },
  bank_statement: { noun: "statement", as: "a PKR bank statement" },
};

/** What the API says about one real document. Never shows sample values. */
export function DocumentView({ document }: { document: ApiDocument | null }) {
  if (!document) return <p>Reading your document…</p>;
  const type = documentType(document.type);
  const summary = type && <DocumentSummary bill={document.fields} type={type} status={document.status} />;
  if (document.status === "processing") {
    return <div className="space-y-3">{summary}<p>Reading your document…</p></div>;
  }
  if (document.status === "failed") {
    return (
      <div className="space-y-3">
        {summary}
        <p className="text-red-800">
          {document.error === "extract_failed" && type
            ? `This document could not be read as ${TYPES[type].as}.`
            : (FAILURES[document.error ?? ""] ?? "This document could not be processed.")}
        </p>
      </div>
    );
  }
  if (!type) return <p>This kind of document cannot be shown yet.</p>;
  const { noun } = TYPES[type];
  if (!document.fields) {
    return <div className="space-y-3">{summary}<p>Your document is saved, but it has no {noun} details.</p></div>;
  }
  return (
    <div className="space-y-4">
      {summary}
      {document.skipped_pages > 0 && (
        <p role="alert" className="rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
          <strong>Some pages were not read.</strong> {document.skipped_pages} page
          {document.skipped_pages === 1 ? " of this PDF was" : "s of this PDF were"} not read, so
          amounts may be missing. Check the {noun} itself.
        </p>
      )}
      <UrduPanel {...explain(document.fields, document.findings, type)} />
      <BillFields bill={document.fields} type={type} />
      {document.findings.length > 0 && <Findings findings={document.findings} noun={noun} />}
      {document.dropped_findings > 0 && (
        <p className="rounded-lg bg-stone-100 p-3 text-sm">
          Some checks could not be shown. Check the {noun} itself.
        </p>
      )}
      {type === "rent_agreement" && <RentQuestions id={document.id} />}
    </div>
  );
}

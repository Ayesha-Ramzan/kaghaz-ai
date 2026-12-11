import { DOCUMENT_TYPES, type DocumentType } from "./bill";
import type { Locale } from "./i18n";

export type AssistantAction =
  | { kind: "history" | "sample" | "latest" | "help" }
  | { kind: "language"; locale: Locale }
  | { kind: "upload"; type?: DocumentType }
  | { kind: "document"; id: string };

const TYPES: Record<DocumentType, RegExp> = {
  electricity_bill: /electricity|electric|bijli|بجلی/u,
  gas_bill: /\bgas\b|گیس/u,
  rent_agreement: /\brent\b|kiray[ae]|کرای/u,
  bank_statement: /\bbank\b|بینک/u,
};

function normalize(text: string) {
  const urduDigits = "۰۱۲۳۴۵۶۷۸۹";
  const arabicDigits = "٠١٢٣٤٥٦٧٨٩";
  return text.toLowerCase().normalize("NFKC")
    .replace(/[۰-۹٠-٩]/g, (digit) => String(Math.max(urduDigits.indexOf(digit), arabicDigits.indexOf(digit))))
    .replace(/[.,!?،؟]/g, " ").replace(/\s+/g, " ").trim();
}

/**
 * Only recognize navigation verbs and known Kaghaz destinations. Other text
 * remains a document question. Never navigate to a URL supplied by a message.
 */
export function assistantAction(input: string): AssistantAction | null {
  const text = normalize(input);
  if (/^(?:help|madad|مدد)$|what can you do|kya kar sakt[ei]|کیا کر سکتے/u.test(text)) return { kind: "help" };
  if (/^(?:please )?(?:switch|change|set|use)\b|zaban badal|زبان بدل|میں کر/u.test(text)) {
    if (/roman urdu|رومن اردو/u.test(text)) return { kind: "language", locale: "ur-Latn" };
    if (/\burdu\b|اردو/u.test(text)) return { kind: "language", locale: "ur" };
    if (/\benglish\b|انگریزی/u.test(text)) return { kind: "language", locale: "en" };
  }
  if (/\b(what|why|when|how|explain|which)\b|کیا|کیوں|کیسے|کب/u.test(text)) return null;
  const open = /\b(open|show|view|go to|take me to|dekha[oy]|dikha[oy]|dikha do|dikhao|kholo|khol do|le jao)\b|دکھا|کھول|لے جا/u.test(text);
  if (/^(?:upload|اپلوڈ|کاغذ اپلوڈ)(?:\s|$)/u.test(text) ||
      /(?:upload|اپلوڈ)\s+(?:kar[on]|karo|karna|کریں|کرنا)/u.test(text) ||
      (open && /\bupload\b|اپلوڈ/u.test(text))) {
    const type = (Object.keys(DOCUMENT_TYPES) as DocumentType[]).find((key) => TYPES[key].test(text));
    return { kind: "upload", type };
  }
  if (!open || /\b(due date|amount|charges|deposit|fee|balance|total)\b|رقم|آخری تاریخ/u.test(text)) return null;
  if (/\bhome\b|ہوم/u.test(text)) return { kind: "upload" };
  if (/\b(history|previous uploads|old uploads)\b|ہسٹری|پرانی دستاویز/u.test(text)) return { kind: "history" };
  if (/\b(sample|demo)\b|نمون/u.test(text)) return { kind: "sample" };
  if (/\b(latest|recent|newest|aakhri|akhri)\b|تازہ|آخری/u.test(text)) return { kind: "latest" };
  const match = text.match(/(?:\b(?:document|bill|dastavez)\b|دستاویز|بل)\s*(?:number|نمبر|#)?\s*([1-9]\d{0,14})(?!\d)/u);
  return match ? { kind: "document", id: match[1] } : null;
}

import type { DocumentType } from "@/lib/bill";

const paths = {
  paper: "M6 3h8l4 4v14H6z M14 3v5h5 M9 12h6 M9 16h6",
  electricity: "m13 2-8 12h6l-1 8 9-12h-6z",
  gas: "M12 22c-4 0-7-2.7-7-6.5 0-3 2-5.1 4-7 0 2.5 1 3.5 2 4 2-2 3-5 2-10 5 4 6 9 6 12.5 0 4-3 7-7 7Z",
  rent: "m3 10 9-7 9 7 M5 9v11h14V9 M10 20v-6h4v6",
  bank: "M3 9h18L12 3z M3 20h18 M6 12v5 M12 12v5 M18 12v5",
  upload: "M12 16V4m-4 4 4-4 4 4 M4 15v5h16v-5",
  history: "M3 12a9 9 0 1 1 3 6.7 M3 12V6m0 6h6 M12 7v5l3 2",
  check: "m8 12 2.5 2.5L16 9 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
  bell: "M18 8a6 6 0 0 0-12 0c0 6-2 6-2 8h16c0-2-2-2-2-8 M10 20h4",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  back: "M19 12H5m6-6-6 6 6 6",
  globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18 M3 12h18 M12 3c2.5 2.5 3.8 5.6 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.6-3.8-9S9.5 5.5 12 3",
  bot: "M7 7h10a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-7a3 3 0 0 1 3-3z M12 7V4 M11.99 3.5h.02 M2 12v3 M22 12v3 M9 12v1 M15 12v1 M9 16h6",
  chat: "M4 5h16v11H9l-5 4V5z M8 9h8 M8 12h5",
  chevron: "m6 9 6 6 6-6",
  send: "M3 11.5 21 3l-5 18-4.5-8L3 11.5z M11.5 13l5-5",
  phone: "M8 3H5a2 2 0 0 0-2 2c0 9 7 16 16 16a2 2 0 0 0 2-2v-3l-5-2-2 2a13 13 0 0 1-6-6l2-2-2-5z",
  audio: "M3 9h4l5-4v14l-5-4H3z M16 9c2 2 2 4 0 6 M19 6c4 4 4 8 0 12",
  mic: "M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0V5z M5 11a7 7 0 0 0 14 0 M12 18v4 M9 22h6",
  close: "M6 6l12 12M18 6 6 18",
} as const;

const typeIcons = {
  electricity_bill: "electricity",
  gas_bill: "gas",
  rent_agreement: "rent",
  bank_statement: "bank",
} as const satisfies Record<DocumentType, keyof typeof paths>;

export function Icon({ name, className = "size-5" }: { name: keyof typeof paths; className?: string }) {
  return (
    <svg aria-hidden="true" className={`shrink-0 ${className}`} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[name]} />
    </svg>
  );
}

export function DocumentIcon({ type }: { type: DocumentType | null }) {
  return <Icon name={type ? typeIcons[type] : "paper"} />;
}

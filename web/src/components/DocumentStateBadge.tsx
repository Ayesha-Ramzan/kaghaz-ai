import type { DocumentStatus } from "@/lib/api";

const STATUS = {
  processing: { label: "Processing", color: "bg-sky-50 text-sky-900" },
  ready: { label: "Ready", color: "bg-emerald-50 text-emerald-900" },
  failed: { label: "Failed", color: "bg-red-50 text-red-900" },
};

export function DocumentStateBadge({ status }: { status: DocumentStatus }) {
  const { label, color } = STATUS[status];
  return <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${color}`}>{label}</span>;
}

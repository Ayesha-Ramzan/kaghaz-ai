"use client";

import type { DocumentStatus } from "@/lib/api";
import { useTranslate } from "./LanguageProvider";

const STATUS = {
  processing: { key: "status.processing", color: "bg-sky-50 text-sky-900" },
  ready: { key: "status.ready", color: "bg-emerald-50 text-emerald-900" },
  failed: { key: "status.failed", color: "bg-red-50 text-red-900" },
} as const;

export function DocumentStateBadge({ status }: { status: DocumentStatus }) {
  const translate = useTranslate();
  const { key, color } = STATUS[status];
  return <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${color}`}>{translate(key)}</span>;
}

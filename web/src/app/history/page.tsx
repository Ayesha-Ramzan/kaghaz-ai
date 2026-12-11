import type { Metadata } from "next";
import { HistoryList } from "@/components/HistoryList";

export const metadata: Metadata = { title: "History · Kaghaz AI" };

export default function HistoryPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="display-title text-4xl text-emerald-950 sm:text-5xl">History</h1>
      <p className="mt-2 mb-6 text-stone-600">Your uploaded documents, newest first.</p>
      <HistoryList />
    </div>
  );
}

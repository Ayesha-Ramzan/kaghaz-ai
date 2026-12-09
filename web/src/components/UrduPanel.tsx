"use client";

import { useState } from "react";

// Amounts, dates and counts: isolated left-to-right so RTL does not reorder them.
const NUMERIC = /((?:PKR )?-?\d(?:[\d,./-]*\d)?%?)/;

export function UrduPanel({ paragraphs, roman }: { paragraphs: string[]; roman?: string[] }) {
  const [latin, setLatin] = useState(false);
  const visible = latin && roman ? roman : paragraphs;
  return (
    <section className="rounded-xl border border-stone-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Explanation in Urdu</h2>
        {roman && (
          <button type="button" aria-pressed={latin} onClick={() => setLatin(!latin)} className="text-sm text-emerald-900 underline">
            Roman Urdu
          </button>
        )}
      </div>
      <div dir={latin ? "ltr" : "rtl"} lang={latin ? "ur-Latn" : "ur"} className={`mt-2 space-y-2 ${latin ? "" : "urdu"}`}>
        {visible.map((paragraph) => (
          <p key={paragraph}>
            {paragraph.split(NUMERIC).map((part, index) =>
              index % 2 ? (
                <bdi key={index} dir="ltr" className="whitespace-nowrap">
                  {part}
                </bdi>
              ) : (
                part
              ),
            )}
          </p>
        ))}
      </div>
    </section>
  );
}

"use client";

import { useState } from "react";

// Amounts, dates and counts: isolated left-to-right so RTL does not reorder them.
const NUMERIC = /((?:PKR )?-?\d(?:[\d,./-]*\d)?%?)/;

export function UrduText({ text }: { text: string }) {
  return text.split(NUMERIC).map((part, index) =>
    index % 2 ? (
      <bdi key={index} dir="ltr" className="whitespace-nowrap">
        {part}
      </bdi>
    ) : (
      part
    ),
  );
}

export function UrduPanel({ urdu, roman }: { urdu: string[]; roman: string[] }) {
  const [latin, setLatin] = useState(false);
  return (
    <section className="rounded-xl border border-stone-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Explanation in Urdu</h2>
        <button
          type="button"
          aria-pressed={latin}
          onClick={() => setLatin(!latin)}
          className="rounded-lg border border-emerald-800 px-3 py-1 text-sm text-emerald-900 aria-pressed:bg-emerald-800 aria-pressed:text-white"
        >
          Roman Urdu
        </button>
      </div>
      <div
        dir={latin ? "ltr" : "rtl"}
        lang={latin ? "ur-Latn" : "ur"}
        className={`mt-2 space-y-2 ${latin ? "" : "urdu"}`}
      >
        {(latin ? roman : urdu).map((line, index) => (
          <p key={index}>
            <UrduText text={line} />
          </p>
        ))}
      </div>
    </section>
  );
}

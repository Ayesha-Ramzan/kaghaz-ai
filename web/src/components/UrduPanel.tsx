"use client";

import { useState } from "react";
import { t, type Locale } from "@/lib/i18n";
import { useLocale } from "./LanguageProvider";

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

export function UrduPanel({ urdu, roman, localeOverride }: {
  urdu: string[];
  roman: string[];
  localeOverride?: Locale;
}) {
  const pageLocale = useLocale();
  const locale = localeOverride ?? pageLocale;
  // Urdu and English show the Urdu script first; Roman Urdu shows Latin first.
  // The toggle is remembered per locale, so switching language resets it.
  const [choice, setChoice] = useState({ locale, latin: locale === "ur-Latn" });
  const latin = choice.locale === locale ? choice.latin : locale === "ur-Latn";

  return (
    <section className="rounded-xl border border-stone-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">
          {latin ? t(locale, "urdu.headingRoman") : t(locale, "urdu.heading")}
        </h2>
        <button
          type="button"
          aria-pressed={latin}
          onClick={() => setChoice({ locale, latin: !latin })}
          className="rounded-lg border border-emerald-800 px-3 py-1 text-sm text-emerald-900 aria-pressed:bg-emerald-800 aria-pressed:text-white"
        >
          {t(locale, "urdu.roman")}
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

"use client";

import { useRef } from "react";
import { LOCALES, type Locale, type MessageKey } from "@/lib/i18n";
import { Icon } from "./Icon";
import { useLanguage } from "./LanguageProvider";

const NOTES: Record<Locale, MessageKey> = {
  en: "language.en.note",
  ur: "language.ur.note",
  "ur-Latn": "language.urLatn.note",
};

/**
 * A native <dialog> gives focus trapping, Escape and the backdrop for free.
 * The list is a radio-like set of buttons: `aria-pressed` carries the choice.
 */
export function LanguageMenu() {
  const { locale, setLocale, translate } = useLanguage();
  const dialog = useRef<HTMLDialogElement>(null);

  function choose(next: Locale) {
    setLocale(next);
    dialog.current?.close();
  }

  return (
    <>
      <button
        type="button"
        aria-label={translate("language.open")}
        aria-haspopup="dialog"
        onClick={() => dialog.current?.showModal()}
        className="grid size-9 shrink-0 place-items-center rounded-lg text-stone-600 hover:bg-stone-100"
      >
        <Icon name="globe" />
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="language-title"
        onClick={(event) => {
          if (event.target === dialog.current) dialog.current?.close();
        }}
        className="language-dialog m-auto w-[min(100%-2rem,28rem)] rounded-2xl border border-stone-200 bg-white p-0 text-stone-900 shadow-xl"
      >
        <div className="p-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 id="language-title" className="text-lg font-bold text-emerald-950">
                {translate("language.title")}
              </h2>
              <p className="mt-1 text-sm leading-relaxed text-stone-600">
                {translate("language.hint")}
              </p>
            </div>
            <button
              type="button"
              onClick={() => dialog.current?.close()}
              aria-label={translate("language.close")}
              className="grid size-8 shrink-0 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"
            >
              <Icon name="close" className="size-5" />
            </button>
          </div>
          <ul className="mt-4 space-y-2">
            {(Object.keys(LOCALES) as Locale[]).map((code) => {
              const selected = code === locale;
              return (
                <li key={code}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => choose(code)}
                    className={`flex w-full items-center justify-between gap-3 rounded-xl border px-4 py-3 text-start ${
                      selected
                        ? "border-emerald-700 bg-emerald-50"
                        : "border-stone-200 hover:border-stone-300 hover:bg-stone-50"
                    }`}
                  >
                    <span className="min-w-0">
                      <span
                        className={`block font-semibold text-emerald-950 ${
                          code === "ur" ? "urdu text-base leading-normal" : ""
                        }`}
                        lang={code}
                        dir={code === "ur" ? "rtl" : "ltr"}
                      >
                        {LOCALES[code]}
                      </span>
                      <span className="mt-0.5 block text-xs text-stone-600">
                        {translate(NOTES[code])}
                      </span>
                    </span>
                    {selected && (
                      <span className="flex shrink-0 items-center gap-1 rounded-full bg-emerald-800 px-2 py-0.5 text-xs font-semibold text-white">
                        <Icon name="check" className="size-3.5" />
                        {translate("language.selected")}
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      </dialog>
    </>
  );
}

"use client";

import { useState, type FormEvent } from "react";
import { askQuestion, MAX_QUESTION_CHARS, questionErrorMessage, type Answer } from "@/lib/api";
import { useLocale, useTranslate } from "./LanguageProvider";
import { UrduText } from "./UrduPanel";

export function RentQuestions({ id }: { id: number }) {
  const locale = useLocale();
  const translate = useTranslate();
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || pending) return;
    setPending(true);
    setAnswer(null);
    setError(null);
    try {
      setAnswer(await askQuestion(id, question.trim()));
    } catch (cause) {
      setError(questionErrorMessage(cause, locale));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-3 rounded-xl border border-stone-200 bg-white p-4">
      <h2 className="font-semibold">{translate("questions.title")}</h2>
      <p className="text-xs text-stone-500">{translate("questions.privacy")}</p>
      <form onSubmit={ask} className="space-y-2">
        <label className="block text-sm font-medium">
          {translate("questions.label")}
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={MAX_QUESTION_CHARS}
            rows={2}
            dir="auto"
            className="mt-1 block w-full rounded-lg border border-stone-300 p-2 font-normal"
          />
        </label>
        <button
          disabled={pending || !question.trim()}
          className="rounded-lg bg-emerald-800 px-4 py-2 font-semibold text-white disabled:opacity-50"
        >
          {translate("questions.ask")}
        </button>
      </form>
      <div aria-live="polite">
        {pending && <p>{translate("questions.reading")}</p>}
        {error && <p className="text-red-800">{error}</p>}
        {answer && !answer.found && <p>{translate("questions.notFound")}</p>}
        {answer?.found && (
          <>
            <p dir="rtl" lang="ur" className="urdu">
              <UrduText text={answer.answer} />
            </p>
            <h3 className="mt-2 text-xs font-semibold text-stone-600 uppercase">
              {translate("questions.from")}
            </h3>
            <ul className="mt-1 space-y-1 text-sm">
              {answer.quotes.map((quote, index) => (
                <li key={index} dir="auto" className="break-words">
                  “{quote}”
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </section>
  );
}

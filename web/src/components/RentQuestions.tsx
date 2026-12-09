"use client";

import { useState, type SubmitEvent } from "react";
import { UrduPanel } from "./UrduPanel";

interface Answer {
  answer: string;
  citations: { excerpt: number; quote: string }[];
}

export function RentQuestions({ id }: { id: number }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);

  async function ask(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!question.trim() || pending) return;
    setPending(true);
    setError(false);
    setAnswer(null);
    try {
      const response = await fetch(`/api/documents/${id}/questions`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
      });
      if (!response.ok) throw new Error("Question failed");
      setAnswer(await response.json());
    } catch {
      setError(true);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-3 rounded-xl border border-stone-200 bg-white p-4">
      <h2 className="font-semibold">Ask about this agreement</h2>
      <form onSubmit={ask} className="space-y-2">
        <label className="block text-sm font-medium" htmlFor="rent-question">Your question</label>
        <textarea
          id="rent-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          rows={2}
          className="block w-full rounded-lg border border-stone-300 p-2"
        />
        <button disabled={pending || !question.trim()} className="rounded-lg bg-emerald-800 px-4 py-2 text-white disabled:opacity-50">
          Ask
        </button>
      </form>
      <div aria-live="polite">
        {pending && <p>Searching the agreement…</p>}
        {error && <p className="text-red-800">The agreement could not be searched. Try again.</p>}
        {answer && !answer.answer && <p>No supporting clause was found for this question.</p>}
        {answer?.answer && (
          <>
            <UrduPanel paragraphs={[answer.answer]} />
            <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm">
              {answer.citations.map(({ excerpt, quote }, index) => (
                <li key={`${excerpt}-${index}`}>Excerpt {excerpt} · “{quote}”</li>
              ))}
            </ol>
          </>
        )}
      </div>
    </section>
  );
}

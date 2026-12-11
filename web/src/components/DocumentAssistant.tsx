"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { usePathname } from "next/navigation";
import { askAssistant, getDocumentPage, MAX_QUESTION_CHARS, type Answer, type HistoryEntry } from "@/lib/api";
import { assistantCopy } from "@/lib/assistant-copy";
import { typeLabel } from "@/lib/i18n";
import { makeRecognition, speechLanguage, type Recognition } from "@/lib/speech";
import { Icon } from "./Icon";
import { useLocale } from "./LanguageProvider";

type Exchange = { question: string; answer?: Answer };

const secondary = "rounded-lg border border-stone-300 px-3 py-1.5 text-sm font-semibold hover:bg-stone-100 disabled:opacity-60";

export function DocumentAssistant() {
  const locale = useLocale();
  const copy = assistantCopy[locale];
  const pathname = usePathname();
  const currentId = pathname?.match(/^\/documents\/([1-9]\d{0,14})$/)?.[1] ?? "";
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  function show() {
    dialog.current?.showModal();
    setOpen(true);
  }

  return (
    <>
      <button
        type="button"
        onClick={show}
        aria-haspopup="dialog"
        className="fixed right-4 bottom-4 z-20 inline-flex items-center gap-2 rounded-full bg-emerald-900 px-4 py-3 text-sm font-semibold text-white shadow-lg hover:bg-emerald-800 sm:right-6 sm:bottom-6"
      >
        <Icon name="chat" className="size-5" /> {copy.title}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="assistant-title"
        onClose={() => setOpen(false)}
        className="fixed inset-auto right-3 bottom-3 m-0 max-h-[calc(100dvh_-_1.5rem)] w-[min(28rem,calc(100%_-_1.5rem))] max-w-none overflow-auto rounded-2xl border border-stone-200 bg-white p-4 shadow-xl backdrop:bg-stone-950/30 sm:p-5"
      >
        <header className="mb-3 flex items-center justify-between gap-3">
          <h2 id="assistant-title" className="font-bold text-emerald-950">{copy.title}</h2>
          <button type="button" aria-label={copy.close} onClick={() => dialog.current?.close()}
            className="rounded-lg p-2 hover:bg-stone-100">
            <Icon name="close" className="size-4" />
          </button>
        </header>
        {open && <AssistantSession key={currentId} initialId={currentId} />}
      </dialog>
    </>
  );
}

function AssistantSession({ initialId }: { initialId: string }) {
  const locale = useLocale();
  const copy = assistantCopy[locale];
  const [id, setId] = useState(initialId);
  const [documents, setDocuments] = useState<HistoryEntry[]>([]);
  const [cursor, setCursor] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    getDocumentPage({ signal: controller.signal })
      .then((page) => {
        setDocuments(page.items.filter(({ status }) => status === "ready"));
        setCursor(page.next_cursor);
      })
      .catch(() => { if (!controller.signal.aborted) setListError(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  async function more() {
    if (cursor === null || loading) return;
    setLoading(true);
    setListError(false);
    try {
      const page = await getDocumentPage({ before: cursor });
      setDocuments((current) => [...current, ...page.items.filter(({ status }) => status === "ready")]);
      setCursor(page.next_cursor);
    } catch {
      setListError(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <label className="block text-sm font-semibold">
        {copy.document}
        <select value={id} onChange={(event) => setId(event.target.value)}
          className="mt-1 block w-full rounded-lg border border-stone-300 bg-white px-2 py-2 font-normal">
          <option value="">{copy.choose}</option>
          {initialId && !documents.some((row) => String(row.id) === initialId) && (
            <option value={initialId}>{copy.document} #{initialId}</option>
          )}
          {documents.map((row) => (
            <option key={row.id} value={row.id}>
              {row.summary?.title || (row.type ? typeLabel(locale, row.type) : copy.document)} #{row.id}
            </option>
          ))}
        </select>
      </label>
      {cursor !== null && <button type="button" className={secondary} disabled={loading} onClick={more}>{copy.more}</button>}
      {loading && <p role="status" className="text-sm text-stone-600">{copy.loading}</p>}
      {listError && <p role="alert" className="text-sm text-red-800">{copy.failed}</p>}
      {!id && !loading && !listError && documents.length === 0 && cursor === null && (
        <p className="text-sm text-stone-600">{copy.empty}</p>
      )}
      <AssistantChat key={id} id={id} />
    </div>
  );
}

function AssistantChat({ id }: { id: string }) {
  const locale = useLocale();
  const copy = assistantCopy[locale];
  const [mode, setMode] = useState<"message" | "voice">("message");
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [pending, setPending] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState<"failed" | "voiceError" | "audioError" | null>(null);
  const recognition = useRef<Recognition | null>(null);
  const utterance = useRef<SpeechSynthesisUtterance | null>(null);
  const requestPending = useRef(false);

  useEffect(() => () => {
    recognition.current?.abort();
    recognition.current = null;
    if (utterance.current) window.speechSynthesis?.cancel();
  }, []);

  function changeMode(next: typeof mode) {
    recognition.current?.abort();
    recognition.current = null;
    if (utterance.current) window.speechSynthesis?.cancel();
    setListening(false);
    setSpeaking(false);
    setError(null);
    setMode(next);
  }

  function listen() {
    if (recognition.current) {
      recognition.current.stop();
      return;
    }
    setError(null);
    try {
      const mic = makeRecognition();
      if (!mic) {
        setError("voiceError");
        return;
      }
      recognition.current = mic;
      mic.lang = speechLanguage(locale);
      mic.interimResults = false;
      mic.onresult = (event) => {
        if (recognition.current === mic) setQuestion((event.results[0]?.[0]?.transcript ?? "").slice(0, MAX_QUESTION_CHARS));
      };
      mic.onerror = () => { if (recognition.current === mic) setError("voiceError"); };
      mic.onend = () => {
        if (recognition.current !== mic) return;
        recognition.current = null;
        setListening(false);
      };
      mic.start();
      setListening(true);
    } catch {
      recognition.current = null;
      setListening(false);
      setError("voiceError");
    }
  }

  function read(text: string) {
    const speaker = window.speechSynthesis;
    if (!speaker || typeof SpeechSynthesisUtterance === "undefined") {
      setError("audioError");
      return;
    }
    setError(null);
    if (speaking) {
      speaker.cancel();
      utterance.current = null;
      setSpeaking(false);
      return;
    }
    const reply = new SpeechSynthesisUtterance(text);
    reply.lang = locale === "ur-Latn" ? "en-PK" : speechLanguage(locale);
    const voice = speaker.getVoices().find((voice) => voice.lang.startsWith(reply.lang.split("-")[0]));
    if (voice) reply.voice = voice;
    utterance.current = reply;
    reply.onend = () => { if (utterance.current === reply) setSpeaking(false); };
    reply.onerror = () => {
      if (utterance.current !== reply) return;
      setSpeaking(false);
      setError("audioError");
    };
    setSpeaking(true);
    speaker.speak(reply);
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    const input = question.trim();
    if (!id || !input || requestPending.current || recognition.current) return;
    requestPending.current = true;
    setPending(true);
    setError(null);
    setQuestion("");
    try {
      const answer = await askAssistant(Number(id), input, locale);
      setExchanges((items) => [...items.slice(-9), { question: input, answer }]);
    } catch {
      setQuestion(input);
      setError("failed");
    } finally {
      requestPending.current = false;
      setPending(false);
    }
  }

  const lastAnswer = exchanges.at(-1)?.answer;
  return (
    <div className="space-y-3">
      <div className="inline-flex gap-1 rounded-xl bg-stone-100 p-1">
        {(["message", "voice"] as const).map((item) => (
          <button key={item} type="button" aria-pressed={mode === item} onClick={() => changeMode(item)}
            className="rounded-lg px-3 py-1.5 text-sm font-semibold aria-pressed:bg-white aria-pressed:text-emerald-950 aria-pressed:shadow-sm">
            {copy[item]}
          </button>
        ))}
      </div>
      <p className="text-xs text-stone-600">{copy.privacy}</p>
      {exchanges.length > 0 && <div aria-live="polite" className="max-h-64 space-y-3 overflow-y-auto">
        {exchanges.map(({ question: text, answer }, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-stone-200 p-3 text-sm">
            <p dir="auto" className="break-words font-semibold text-emerald-950">{text}</p>
            <p dir="auto" className="break-words">{answer?.found ? answer.answer : copy.notFound}</p>
            {!!answer?.quotes.length && <details>
              <summary className="cursor-pointer font-semibold text-emerald-800">{copy.sources}</summary>
              <ul className="space-y-1 pt-1 text-xs text-stone-700">
                {answer.quotes.map((quote, row) => <li key={row} dir="auto" className="break-words">“{quote}”</li>)}
              </ul>
            </details>}
          </div>
        ))}
      </div>}
      {mode === "voice" && <div className="space-y-2">
        <p className="text-xs text-stone-600">{copy.voicePrivacy}</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={!id || pending} aria-pressed={listening} onClick={listen}
            className={`${secondary} inline-flex items-center gap-2 aria-pressed:border-red-700 aria-pressed:text-red-800`}>
            <Icon name="mic" className="size-4" /> {listening ? copy.stopMic : copy.mic}
          </button>
          {lastAnswer?.found && <button type="button" onClick={() => read(lastAnswer.answer)} className={secondary}>
            {speaking ? copy.stopAudio : copy.listen}
          </button>}
        </div>
      </div>}
      <form onSubmit={ask} className="flex items-end gap-2">
        <label className="min-w-0 flex-1 text-sm font-semibold">
          {copy.question}
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)}
            dir="auto" rows={2} maxLength={MAX_QUESTION_CHARS} disabled={pending}
            className="mt-1 block w-full rounded-lg border border-stone-300 p-2 font-normal" />
        </label>
        <button disabled={!id || !question.trim() || pending || listening}
          className="rounded-lg bg-emerald-900 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">
          {copy.send}
        </button>
      </form>
      {pending && <p role="status" className="text-sm text-stone-600">{copy.thinking}</p>}
      {error && <p role="alert" className="text-sm text-red-800">{copy[error]}</p>}
    </div>
  );
}

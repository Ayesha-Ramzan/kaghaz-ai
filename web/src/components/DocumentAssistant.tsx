"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { usePathname } from "next/navigation";
import { askAssistant, getDocumentPage, MAX_QUESTION_CHARS, type Answer, type HistoryEntry } from "@/lib/api";
import { assistantCopy } from "@/lib/assistant-copy";
import { typeLabel } from "@/lib/i18n";
import { makeRecognition, speechLanguage, type Recognition } from "@/lib/speech";
import { Icon } from "./Icon";
import { useLocale } from "./LanguageProvider";
import styles from "./DocumentAssistant.module.css";

type Exchange = { question: string; answer?: Answer };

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
        className={styles.launcher}
      >
        <span className={styles.launcherMark}><Icon name="chat" className="size-[1.15rem]" /></span>
        {copy.title}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="assistant-title"
        onClose={() => setOpen(false)}
        className={styles.panel}
      >
        <header className={styles.header}>
          <span className={styles.headerMark}><Icon name="chat" className="size-5" /></span>
          <h2 id="assistant-title">{copy.title}</h2>
          <button type="button" aria-label={copy.close} onClick={() => dialog.current?.close()}
            className={styles.close}>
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
    <div className={`${styles.body} space-y-3`}>
      <div>
        <label htmlFor="assistant-document" className={styles.documentLabel}>{copy.document}</label>
        <div className={styles.documentControl}>
          <span className={styles.fieldMark}><Icon name="paper" className="size-4" /></span>
          <select id="assistant-document" value={id} onChange={(event) => setId(event.target.value)}>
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
          <Icon name="chevron" className={`${styles.chevron} size-4`} />
        </div>
      </div>
      {cursor !== null && <button type="button" className={styles.pagination} disabled={loading} onClick={more}>{copy.more}</button>}
      {loading && <p role="status" className={styles.caption}>{copy.loading}</p>}
      {listError && <p role="alert" className={styles.notice}>{copy.failed}</p>}
      {!id && !loading && !listError && documents.length === 0 && cursor === null && (
        <p className={styles.caption}>{copy.empty}</p>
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
  const thread = useRef<HTMLDivElement>(null);

  useEffect(() => () => {
    recognition.current?.abort();
    recognition.current = null;
    if (utterance.current) window.speechSynthesis?.cancel();
  }, []);

  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
  }, [exchanges]);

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
      <div className={styles.mode}>
        {(["message", "voice"] as const).map((item) => (
          <button key={item} type="button" aria-pressed={mode === item} onClick={() => changeMode(item)}>
            <Icon name={item === "message" ? "chat" : "mic"} className="size-4" />
            {copy[item]}
          </button>
        ))}
      </div>
      {exchanges.length > 0 && <div ref={thread} aria-live="polite" className={styles.thread}>
        {exchanges.map(({ question: text, answer }, index) => (
          <div key={index} className={styles.exchange}>
            <div className={styles.question}><p dir="auto">{text}</p></div>
            <div className={styles.response}>
              <span className={styles.assistantMark}><Icon name="chat" className="size-4" /></span>
              <div className={styles.answer}>
                <p dir="auto">{answer?.found ? answer.answer : copy.notFound}</p>
                {!!answer?.quotes.length && <details className={styles.sources}>
                  <summary>{copy.sources}</summary>
                  <ul>
                    {answer.quotes.map((quote, row) => <li key={row} dir="auto">“{quote}”</li>)}
                  </ul>
                </details>}
              </div>
            </div>
          </div>
        ))}
      </div>}
      {mode === "voice" && <div className="space-y-2">
        <div className={styles.voice}>
          <button type="button" disabled={!id || pending} aria-pressed={listening} onClick={listen}>
            <Icon name="mic" className="size-4" /> {listening ? copy.stopMic : copy.mic}
          </button>
          {lastAnswer?.found && <button type="button" onClick={() => read(lastAnswer.answer)} aria-pressed={speaking}>
            <Icon name="audio" className="size-4" /> {speaking ? copy.stopAudio : copy.listen}
          </button>}
        </div>
        <p className={styles.caption}>{copy.voicePrivacy}</p>
      </div>}
      <form onSubmit={ask} className={styles.composer}>
        <label htmlFor="assistant-question" className="sr-only">{copy.question}</label>
        <textarea id="assistant-question" value={question} onChange={(event) => setQuestion(event.target.value)}
          placeholder={copy.question} dir="auto" rows={2} maxLength={MAX_QUESTION_CHARS} disabled={pending} />
        <button type="submit" className={styles.send} disabled={!id || !question.trim() || pending || listening}>
          <Icon name="send" className="size-4" />
          {copy.send}
        </button>
      </form>
      {pending && <p role="status" className={`${styles.caption} inline-flex items-center gap-2`}>
        <span aria-hidden="true" className="size-3 rounded-full border-2 border-emerald-200 border-t-emerald-800 motion-safe:animate-spin" />
        {copy.thinking}
      </p>}
      {error && <p role="alert" className={styles.notice}>{copy[error]}</p>}
      <p className={styles.caption}>{copy.privacy}</p>
    </div>
  );
}

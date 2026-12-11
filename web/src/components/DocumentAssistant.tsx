"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { usePathname, useRouter } from "next/navigation";
import { askAssistant, getDocumentPage, MAX_QUESTION_CHARS, type Answer, type HistoryEntry } from "@/lib/api";
import { assistantAction } from "@/lib/assistant-actions";
import { assistantCopy } from "@/lib/assistant-copy";
import { MAX_EXCHANGES, readConversation, saveConversation } from "@/lib/assistant-history";
import { PANEL_CORNERS, useAssistantPanel } from "@/lib/assistant-panel";
import { typeLabel } from "@/lib/i18n";
import { makeRecognition, speechLanguage, type Recognition } from "@/lib/speech";
import { Icon } from "./Icon";
import { useLanguage, useLocale } from "./LanguageProvider";
import styles from "./DocumentAssistant.module.css";

type Draft = { question: string; time: number; answer?: never };
type Request = { controller: AbortController; call?: symbol };

function createDraft(question: string): Draft {
  return { question, time: Date.now() };
}

export function DocumentAssistant() {
  const locale = useLocale();
  const copy = assistantCopy[locale];
  const pathname = usePathname();
  const currentId = pathname?.match(/^\/documents\/([1-9]\d{0,14})$/)?.[1] ?? "";
  const { dialog, bounds, start, move, finish, key } = useAssistantPanel();
  const [open, setOpen] = useState(false);

  function toggle() {
    if (dialog.current?.open) {
      dialog.current.close();
    } else if (dialog.current) {
      dialog.current.show();
      setOpen(true);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="assistant-panel"
        className={styles.launcher}
      >
        <span className={styles.launcherMark}><Icon name="bot" className="size-5" /></span>
        {copy.launcher}
      </button>
      <dialog
        id="assistant-panel"
        ref={dialog}
        aria-labelledby="assistant-title"
        onClose={() => setOpen(false)}
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            dialog.current?.close();
          }
        }}
        data-resized={!!bounds}
        style={bounds}
        className={styles.panel}
      >
        <div className={styles.panelFrame}>
          <header className={styles.header}>
            <span className={styles.headerMark}><Icon name="bot" className="size-5" /></span>
            <h2 id="assistant-title">{copy.title}</h2>
            <button type="button" aria-label={copy.close} onClick={() => dialog.current?.close()}
              className={styles.close}>
              <Icon name="close" className="size-4" />
            </button>
          </header>
          {open && <AssistantSession initialId={currentId} />}
        </div>
        {open && PANEL_CORNERS.map((corner) => (
          <button
            key={corner}
            type="button"
            data-corner={corner}
            aria-label={copy[corner]}
            className={styles.grip}
            onPointerDown={start}
            onPointerMove={(event) => move(event, corner)}
            onPointerUp={finish}
            onPointerCancel={finish}
            onLostPointerCapture={finish}
            onKeyDown={(event) => key(event, corner)}
          />
        ))}
      </dialog>
    </>
  );
}

function AssistantSession({ initialId }: { initialId: string }) {
  const locale = useLocale();
  const copy = assistantCopy[locale];
  const [selection, setSelection] = useState<string | null>(null);
  const id = selection ?? initialId;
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
          <select id="assistant-document" value={id} onChange={(event) => setSelection(event.target.value)}>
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
      <AssistantChat key={id} id={id} latestId={documents[0]?.id} />
    </div>
  );
}

function AssistantChat({ id, latestId }: { id: string; latestId?: number }) {
  const router = useRouter();
  const { locale, setLocale } = useLanguage();
  const copy = assistantCopy[locale];
  const [mode, setMode] = useState<"message" | "voice">("voice");
  const [question, setQuestion] = useState("");
  const [conversation, setConversation] = useState(() => readConversation(id));
  const [pending, setPending] = useState<Draft | null>(null);
  const [inCall, setInCall] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState<"failed" | "voiceError" | "audioError" | "storageError" | null>(null);
  const activeCall = useRef<symbol | null>(null);
  const recognition = useRef<Recognition | null>(null);
  const utterance = useRef<SpeechSynthesisUtterance | null>(null);
  const request = useRef<Request | null>(null);
  const thread = useRef<HTMLDivElement>(null);

  useEffect(() => () => {
    activeCall.current = null;
    const mic = recognition.current;
    recognition.current = null;
    mic?.abort();
    if (utterance.current) window.speechSynthesis?.cancel();
    utterance.current = null;
    request.current?.controller.abort();
  }, []);

  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
  }, [conversation.exchanges, pending, mode]);

  useEffect(() => {
    if (id && conversation.remember) saveConversation(id, conversation.exchanges);
  }, [id, conversation]);

  function endCall() {
    activeCall.current = null;
    const mic = recognition.current;
    recognition.current = null;
    mic?.abort();
    if (utterance.current) {
      utterance.current = null;
      window.speechSynthesis?.cancel();
    }
    if (request.current?.call) {
      request.current.controller.abort();
      request.current = null;
      setPending(null);
    }
    setInCall(false);
    setListening(false);
    setSpeaking(false);
  }

  function changeMode(next: typeof mode) {
    if (next === mode) return;
    endCall();
    setError(null);
    setMode(next);
  }

  function capture(call: symbol) {
    if (activeCall.current !== call) return;
    try {
      const mic = makeRecognition();
      if (!mic) throw new Error("Speech recognition is unavailable");
      let transcript = "";
      recognition.current = mic;
      mic.lang = speechLanguage(locale);
      mic.interimResults = false;
      mic.onresult = (event) => {
        if (recognition.current === mic) {
          transcript = (event.results[0]?.[0]?.transcript ?? "").trim().slice(0, MAX_QUESTION_CHARS);
        }
      };
      mic.onerror = () => {
        if (recognition.current !== mic) return;
        recognition.current = null;
        endCall();
        setError("voiceError");
      };
      mic.onend = () => {
        if (recognition.current !== mic) return;
        recognition.current = null;
        setListening(false);
        if (transcript) void send(transcript, call);
        else endCall();
      };
      mic.start();
      setListening(true);
    } catch {
      recognition.current = null;
      endCall();
      setError("voiceError");
    }
  }

  function startCall() {
    if (request.current || activeCall.current) return;
    setError(null);
    const call = Symbol("assistant call");
    activeCall.current = call;
    setInCall(true);
    capture(call);
  }

  function speak(text: string, call: symbol) {
    if (activeCall.current !== call) return;
    try {
      const speaker = window.speechSynthesis;
      if (!speaker || typeof SpeechSynthesisUtterance === "undefined") {
        throw new Error("Speech synthesis is unavailable");
      }
      const reply = new SpeechSynthesisUtterance(text);
      reply.lang = locale === "ur-Latn" ? "en-PK" : speechLanguage(locale);
      const voice = speaker.getVoices().find((voice) => voice.lang.startsWith(reply.lang.split("-")[0]));
      if (voice) reply.voice = voice;
      utterance.current = reply;
      reply.onend = () => {
        if (utterance.current !== reply) return;
        utterance.current = null;
        setSpeaking(false);
        capture(call);
      };
      reply.onerror = () => {
        if (utterance.current !== reply) return;
        utterance.current = null;
        endCall();
        setError("audioError");
      };
      setSpeaking(true);
      speaker.speak(reply);
    } catch {
      endCall();
      setError("audioError");
    }
  }

  function runAction(input: string): Answer | null {
    const action = assistantAction(input);
    if (!action) return null;
    let destination: string;
    let answer: string;
    switch (action.kind) {
      case "help":
        return { found: true, answer: copy.help, quotes: [] };
      case "language":
        setLocale(action.locale);
        return { found: true, answer: copy.changedLanguage, quotes: [] };
      case "history":
        destination = "/history";
        answer = copy.openedHistory;
        break;
      case "upload":
        destination = action.type ? `/?type=${action.type}` : "/";
        answer = copy.openedUpload;
        break;
      case "sample":
        destination = "/documents/sample";
        answer = copy.openedSample;
        break;
      case "latest":
        if (!latestId) return { found: true, answer: copy.noLatest, quotes: [] };
        destination = `/documents/${latestId}`;
        answer = copy.openedDocument;
        break;
      case "document":
        destination = `/documents/${action.id}`;
        answer = copy.openedDocument;
        break;
    }
    router.push(destination);
    return { found: true, answer, quotes: [] };
  }

  function append(draft: Draft, answer: Answer) {
    setConversation((current) => ({
      ...current,
      exchanges: [...current.exchanges, { ...draft, answer }].slice(-MAX_EXCHANGES),
    }));
  }

  async function send(input: string, call?: symbol) {
    if (!input || request.current || (call && activeCall.current !== call)) return;
    const draft = createDraft(input);
    const localAnswer = runAction(input) ?? (!id
      ? { found: true, answer: copy.chooseForQuestion, quotes: [] }
      : null);
    setError(null);
    if (localAnswer) {
      append(draft, localAnswer);
      if (call) speak(localAnswer.answer, call);
      return;
    }
    const controller = new AbortController();
    const submission = { controller, call };
    request.current = submission;
    setPending(draft);
    setError(null);
    let answer: Answer | undefined;
    try {
      answer = await askAssistant(Number(id), input, locale, controller.signal);
      if (controller.signal.aborted) return;
      append(draft, answer);
    } catch {
      if (controller.signal.aborted) return;
      setQuestion(input);
      if (call) endCall();
      setError("failed");
    } finally {
      if (request.current === submission) {
        request.current = null;
        setPending(null);
      }
    }
    if (call && answer) speak(answer.found ? answer.answer : copy.notFound, call);
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || request.current) return;
    void send(question.trim());
    setQuestion("");
  }

  function remember(checked: boolean) {
    if (!id) return;
    if (!saveConversation(id, checked ? conversation.exchanges : null)) {
      setError("storageError");
      return;
    }
    setConversation((current) => ({ ...current, remember: checked }));
  }

  function clear() {
    if (pending) return;
    if (conversation.remember && !saveConversation(id, [])) {
      setError("storageError");
      return;
    }
    setConversation((current) => ({ ...current, exchanges: [] }));
  }

  const voiceMode = mode === "voice";
  const time = new Intl.DateTimeFormat(locale === "ur-Latn" ? "ur-PK" : locale, {
    hour: "numeric", minute: "2-digit",
  });
  const turns = pending ? [...conversation.exchanges, pending] : conversation.exchanges;

  return (
    <div className={styles.chat}>
      <div className={styles.mode}>
        {(["message", "voice"] as const).map((item) => (
          <button key={item} type="button" aria-pressed={mode === item} onClick={() => changeMode(item)}>
            <Icon name={item === "message" ? "chat" : "phone"} className="size-4" />
            {copy[item]}
          </button>
        ))}
      </div>

      {voiceMode && (
        <div className={styles.callStage}>
          <span className={styles.callMark} data-listening={listening}>
            <Icon name={speaking ? "audio" : "mic"} className="size-5" />
          </span>
          <p role="status">{listening ? copy.listening : speaking ? copy.speaking : copy.calling}</p>
        </div>
      )}

      <div ref={thread} aria-live="polite" className={styles.thread}>
        {turns.map((turn, index) => {
          const answer = turn.answer;
          return (
            <div key={index} className={styles.exchange}>
              <div className={styles.question}>
                <div className={styles.bubbleMeta}><strong>{copy.you}</strong><time>{time.format(turn.time)}</time></div>
                <p dir="auto">{turn.question}</p>
              </div>
              {answer && <div className={styles.response}>
                <span className={styles.assistantMark}><Icon name="bot" className="size-4" /></span>
                <div className={styles.answer}>
                  <div className={styles.bubbleMeta}><strong>{copy.title}</strong></div>
                  <p dir="auto">{answer.found ? answer.answer : copy.notFound}</p>
                  {answer.quotes.length > 0 && <details className={styles.sources}>
                    <summary>{copy.sources}</summary>
                    <ul>{answer.quotes.map((quote, row) => <li key={row} dir="auto">“{quote}”</li>)}</ul>
                  </details>}
                </div>
              </div>}
            </div>
          );
        })}
      </div>

      {pending && <p role="status" className={`${styles.caption} inline-flex items-center gap-2`}>
        <span aria-hidden="true" className="size-3 rounded-full border-2 border-emerald-200 border-t-emerald-800 motion-safe:animate-spin" />
        {copy.thinking}
      </p>}
      {error && <p role="alert" className={styles.notice}>{copy[error]}</p>}

      {voiceMode ? (
        <div className={styles.callFooter}>
          <button type="button" className={styles.callButton} data-active={inCall} disabled={!inCall && !!pending}
            onClick={inCall ? endCall : startCall}>
            <Icon name="phone" className="size-4" /> {inCall ? copy.endCall : copy.startCall}
          </button>
          <p className={styles.caption}>{id ? copy.voicePrivacy : copy.commandHint}</p>
          {!id && <p className={styles.caption}>{copy.voicePrivacy}</p>}
        </div>
      ) : (
        <div className={styles.messageFooter}>
          <div className={styles.storage}>
            <label><input type="checkbox" checked={conversation.remember} disabled={!id}
              onChange={(event) => remember(event.target.checked)} /> {copy.remember}</label>
            <button type="button" disabled={!!pending || !conversation.exchanges.length} onClick={clear}>{copy.clear}</button>
          </div>
          <form onSubmit={ask} className={styles.composer}>
            <label htmlFor="assistant-question" className="sr-only">{copy.question}</label>
            <textarea id="assistant-question" value={question} onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }}
              placeholder={copy.placeholder} enterKeyHint="send" dir="auto" rows={1} maxLength={MAX_QUESTION_CHARS} disabled={!!pending} />
            <button type="submit" className={styles.send} aria-label={copy.send} disabled={!question.trim() || !!pending}>
              <Icon name="send" className="size-4" />
            </button>
          </form>
          <p className={styles.caption}>{id ? copy.privacy : copy.commandHint}</p>
        </div>
      )}
    </div>
  );
}

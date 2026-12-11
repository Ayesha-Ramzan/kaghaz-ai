import type { Locale } from "./i18n";

type SpeechEvent = { results: ArrayLike<ArrayLike<{ transcript: string }>> };

export interface Recognition {
  lang: string;
  interimResults: boolean;
  onresult: ((event: SpeechEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

export function makeRecognition(): Recognition | null {
  const browser = window as Window & {
    SpeechRecognition?: new () => Recognition;
    webkitSpeechRecognition?: new () => Recognition;
  };
  const Constructor = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
  return Constructor ? new Constructor() : null;
}

export function speechLanguage(locale: Locale): string {
  return locale === "en" ? "en-US" : "ur-PK";
}

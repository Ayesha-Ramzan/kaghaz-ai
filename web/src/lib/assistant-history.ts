import type { Answer } from "./api";

export type Exchange = { question: string; time: number; answer: Answer };

export const MAX_EXCHANGES = 10;

function storageKey(id: string) {
  return `kaghaz-assistant:${id}`;
}

function isExchange(value: unknown): value is Exchange {
  if (!value || typeof value !== "object") return false;
  const { question, time, answer } = value as Partial<Exchange>;
  return typeof question === "string" && typeof time === "number" && Number.isFinite(new Date(time).getTime()) &&
    !!answer && typeof answer.found === "boolean" && typeof answer.answer === "string" &&
    Array.isArray(answer.quotes) && answer.quotes.every((quote) => typeof quote === "string");
}

export function readConversation(id: string): { remember: boolean; exchanges: Exchange[] } {
  try {
    const value = id && window.localStorage.getItem(storageKey(id));
    if (value) {
      const saved: unknown = JSON.parse(value);
      if (Array.isArray(saved)) {
        return { remember: true, exchanges: saved.filter(isExchange).slice(-MAX_EXCHANGES) };
      }
    }
  } catch { /* Some browsers disallow local storage. */ }
  return { remember: false, exchanges: [] };
}

export function saveConversation(id: string, exchanges: Exchange[] | null): boolean {
  try {
    if (exchanges) window.localStorage.setItem(storageKey(id), JSON.stringify(exchanges));
    else window.localStorage.removeItem(storageKey(id));
    return true;
  } catch {
    return false;
  }
}

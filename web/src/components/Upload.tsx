"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { ApiError, errorMessage, MAX_UPLOAD_BYTES, uploadDocument } from "@/lib/api";
import { DOCUMENT_TYPES, type DocumentType } from "@/lib/bill";
import { typeLabel } from "@/lib/i18n";
import { DocumentIcon, Icon } from "./Icon";
import { useLocale, useTranslate } from "./LanguageProvider";

const button = "cursor-pointer rounded-lg px-4 py-2.5 text-center text-sm font-semibold has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-emerald-700";

export function Upload({ processing = false, onUploaded, initialType = "electricity_bill" }: {
  processing?: boolean;
  initialType?: DocumentType;
  onUploaded?: (documentId: number) => void;
} = {}) {
  const locale = useLocale();
  const translate = useTranslate();
  const pending = useRef(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const working = busy || processing;
  const [over, setOver] = useState(false);
  const [type, setType] = useState<DocumentType>(initialType);
  const [error, setError] = useState<{ text: string; offline: boolean } | null>(null);

  // A file dropped beside the box would otherwise replace the app with that file.
  useEffect(() => {
    const block = (event: Event) => event.preventDefault();
    window.addEventListener("dragover", block);
    window.addEventListener("drop", block);
    return () => {
      window.removeEventListener("dragover", block);
      window.removeEventListener("drop", block);
    };
  }, []);

  function selectFile(next: File | undefined) {
    if (!next || working || pending.current) return;
    setError(null);
    if (next.size > MAX_UPLOAD_BYTES) {
      setFile(null);
      setError({ text: errorMessage(new ApiError(413), locale), offline: false });
      return;
    }
    setFile(next);
  }

  async function send() {
    if (!file || working || pending.current) return;
    pending.current = true;
    setBusy(true);
    setError(null);
    try {
      const uploaded = await uploadDocument(file, type);
      setFile(null);
      onUploaded?.(uploaded.id);
    } catch (cause) {
      const offline = cause instanceof ApiError && cause.unreachable;
      setError({ text: errorMessage(cause, locale), offline });
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  function pick(event: ChangeEvent<HTMLInputElement>) {
    selectFile(event.target.files?.[0]);
    event.target.value = ""; // so picking the same file again retries
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    selectFile(event.dataTransfer.files[0]);
  }

  return (
    <div>
      <fieldset className="mb-4" disabled={working}>
        <legend className="mb-2 text-sm font-semibold text-stone-700">{translate("upload.type")}</legend>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          {(Object.keys(DOCUMENT_TYPES) as DocumentType[]).map((value) => (
            <label key={value}
              className="group flex min-h-21 cursor-pointer flex-col items-start justify-center gap-2 rounded-xl border border-emerald-900/12 bg-white px-3 py-2.5 text-sm font-semibold text-stone-700 transition-colors hover:border-emerald-600 has-[:checked]:border-emerald-700 has-[:checked]:bg-emerald-50 has-[:checked]:text-emerald-950 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-emerald-700">
              <input type="radio" name="document-type" value={value} checked={type === value}
                onChange={() => setType(value)} className="sr-only" />
              <span className="icon-tile size-8 group-has-[:checked]:bg-emerald-100"><DocumentIcon type={value} /></span>
              <span>{typeLabel(locale, value)}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div
        onDragOver={(event) => {
          event.preventDefault();
          if (!working) setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`flex flex-col items-center gap-3 rounded-xl border border-dashed p-4 text-center sm:py-4 ${
          over ? "border-emerald-700 bg-emerald-50" : "border-emerald-900/20 bg-emerald-50/40"
        }`}
      >
        <span className="icon-tile size-11 bg-white">
          <Icon name="upload" />
        </span>
        <p className="hidden text-sm font-semibold text-stone-700 pointer-fine:block">{translate("upload.drag")}</p>
        <div className="flex flex-wrap justify-center gap-2">
          <label className={`${button} bg-emerald-900 text-white hover:bg-emerald-800`}>
            {translate("upload.choose")}
            <input type="file" accept="application/pdf,image/jpeg,image/png" onChange={pick}
              disabled={working} className="sr-only" />
          </label>
          <label className={`${button} border border-emerald-800 bg-white text-emerald-900 pointer-fine:hidden`}>
            {translate("upload.photo")}
            <input type="file" accept="image/jpeg,image/png" capture="environment" onChange={pick}
              disabled={working} className="sr-only" />
          </label>
        </div>
        <p className="text-center text-xs text-stone-500">{translate("upload.hint")}</p>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-end gap-3">
        {file && <p className="me-auto inline-flex min-w-0 max-w-full items-center gap-2 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-sm text-emerald-950"><Icon name="paper" className="size-4" /><bdi className="break-all">{file.name}</bdi></p>}
        <button
          type="button"
          onClick={send}
          disabled={!file || working}
          aria-busy={working}
          className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg bg-emerald-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:bg-stone-200 disabled:text-stone-600 aria-busy:bg-emerald-900 aria-busy:text-white"
        >
          {working && (
            <span
              aria-hidden="true"
              className="size-4 shrink-0 rounded-full border-2 border-white/35 border-t-white motion-safe:animate-spin"
            />
          )}
          {translate(busy ? "upload.busy" : processing ? "upload.processing" : "upload.process")}
        </button>
      </div>
      <div aria-live="polite" className={error ? "mt-3" : undefined}>
        {working && <p className="sr-only">{translate(busy ? "upload.busy" : "upload.processing")}</p>}
        {error && (
          <div className="rounded-lg bg-red-50 p-3 text-red-900">
            <p>{error.text}</p>
            {error.offline && (
              <p className="mt-1">
                {translate("upload.notUploaded")}{" "}
                <Link href="/documents/sample" className="font-semibold underline">
                  {translate("home.sample")}
                </Link>
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

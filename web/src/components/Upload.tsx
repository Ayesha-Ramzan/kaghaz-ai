"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ChangeEvent, type DragEvent } from "react";
import { ApiError, errorMessage, MAX_UPLOAD_BYTES, uploadDocument } from "@/lib/api";
import { DOCUMENT_TYPES, type DocumentType } from "@/lib/bill";
import { typeLabel } from "@/lib/i18n";
import { DocumentIcon, Icon } from "./Icon";
import { useLocale, useTranslate } from "./LanguageProvider";

const button = "cursor-pointer rounded-lg px-4 py-2.5 text-center text-sm font-semibold has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-emerald-700";

export function Upload() {
  const router = useRouter();
  const locale = useLocale();
  const translate = useTranslate();
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const [type, setType] = useState<DocumentType>("electricity_bill");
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

  async function send(file: File | undefined) {
    if (!file || busy) return;
    setError(null);
    if (file.size > MAX_UPLOAD_BYTES) {
      setError({ text: errorMessage(new ApiError(413), locale), offline: false });
      return;
    }
    setBusy(true);
    try {
      const document = await uploadDocument(file, type);
      router.push(`/documents/${document.id}`);
    } catch (cause) {
      const offline = cause instanceof ApiError && cause.unreachable;
      setError({ text: errorMessage(cause, locale), offline });
      setBusy(false);
    }
  }

  function pick(event: ChangeEvent<HTMLInputElement>) {
    send(event.target.files?.[0]);
    event.target.value = ""; // so picking the same file again retries
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    send(event.dataTransfer.files[0]);
  }

  return (
    <div>
      <fieldset className="mb-4" disabled={busy}>
        <legend className="mb-2 text-sm font-semibold text-stone-700">{translate("upload.type")}</legend>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          {(Object.keys(DOCUMENT_TYPES) as DocumentType[]).map((value) => (
            <label key={value}
              className="flex min-h-20 cursor-pointer flex-col items-start justify-center gap-2 rounded-xl border border-stone-200 px-3 py-2.5 text-sm font-semibold text-stone-700 hover:border-emerald-700 has-[:checked]:border-emerald-700 has-[:checked]:bg-emerald-50 has-[:checked]:text-emerald-950 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-emerald-700">
              <input type="radio" name="document-type" value={value} checked={type === value}
                onChange={() => setType(value)} className="sr-only" />
              <DocumentIcon type={value} />
              <span>{typeLabel(locale, value)}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`flex flex-col items-center gap-3 rounded-xl border border-dashed p-5 text-center sm:py-7 ${
          over ? "border-emerald-700 bg-emerald-50" : "border-stone-300 bg-stone-50"
        }`}
      >
        <span className="grid size-10 place-items-center rounded-xl bg-white text-emerald-800">
          <Icon name="upload" />
        </span>
        <p className="hidden text-sm font-semibold text-stone-700 pointer-fine:block">{translate("upload.drag")}</p>
        <div className="flex flex-wrap justify-center gap-2">
          <label className={`${button} bg-emerald-900 text-white hover:bg-emerald-800`}>
            {translate("upload.choose")}
            <input type="file" accept="application/pdf,image/jpeg,image/png" onChange={pick}
              disabled={busy} className="sr-only" />
          </label>
          <label className={`${button} border border-emerald-800 bg-white text-emerald-900 pointer-fine:hidden`}>
            {translate("upload.photo")}
            <input type="file" accept="image/jpeg,image/png" capture="environment" onChange={pick}
              disabled={busy} className="sr-only" />
          </label>
        </div>
        <p className="text-center text-xs text-stone-500">{translate("upload.hint")}</p>
      </div>
      <div aria-live="polite" className="mt-3">
        {busy && <p>{translate("upload.busy")}</p>}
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

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ChangeEvent, type DragEvent } from "react";
import { ApiError, errorMessage, MAX_UPLOAD_BYTES, uploadDocument } from "@/lib/api";
import type { DocumentType } from "@/lib/bill";

const button = "block w-full cursor-pointer rounded-lg px-4 py-3 text-center font-semibold";

export function Upload() {
  const router = useRouter();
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
      setError({ text: errorMessage(new ApiError(413)), offline: false });
      return;
    }
    setBusy(true);
    try {
      const document = await uploadDocument(file, type);
      router.push(`/documents/${document.id}`);
    } catch (cause) {
      const offline = cause instanceof ApiError && cause.unreachable;
      setError({ text: errorMessage(cause), offline });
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
      <label className="mb-3 block text-sm font-medium">
        Document type
        <select
          value={type}
          disabled={busy}
          onChange={(event) => setType(event.target.value as DocumentType)}
          className="mt-1 block w-full rounded-lg border border-stone-300 bg-white p-2"
        >
          <option value="electricity_bill">Electricity bill</option>
          <option value="gas_bill">Gas bill</option>
          <option value="rent_agreement">Rent agreement</option>
          <option value="bank_statement">Bank statement</option>
        </select>
      </label>
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`space-y-3 rounded-xl border-2 border-dashed p-5 ${
          over ? "border-emerald-700 bg-emerald-50" : "border-stone-300 bg-white"
        }`}
      >
        <p className="hidden text-center text-stone-600 md:block">Drag a bill here, or</p>
        {/* Camera only on touch devices: desktops ignore `capture`. */}
        <label className={`${button} bg-emerald-800 text-white pointer-fine:hidden`}>
          Take a photo
          <input
            type="file"
            accept="image/jpeg,image/png"
            capture="environment"
            onChange={pick}
            disabled={busy}
            className="sr-only"
          />
        </label>
        <label className={`${button} border border-emerald-800 text-emerald-900`}>
          Choose a file
          <input
            type="file"
            accept="application/pdf,image/jpeg,image/png"
            onChange={pick}
            disabled={busy}
            className="sr-only"
          />
        </label>
        <p className="text-center text-xs text-stone-500">PDF, JPG or PNG, up to 10 MB</p>
      </div>
      <div aria-live="polite" className="mt-3">
        {busy && <p>Uploading…</p>}
        {error && (
          <div className="rounded-lg bg-red-50 p-3 text-red-900">
            <p>{error.text}</p>
            {error.offline && (
              <p className="mt-1">
                Your file was not uploaded.{" "}
                <Link href="/documents/sample" className="font-semibold underline">
                  See a sample bill
                </Link>
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Upload } from "@/components/Upload";

const steps = [
  { icon: "upload", title: "Upload", text: "Choose a document type and add a file or photo." },
  { icon: "check", title: "Read and check", text: "See the key details in Urdu and check the figures against the document." },
  { icon: "bell", title: "Get reminders", text: "With Discord connected, get reminders for bill payments and rent." },
] as const;

export default function Home() {
  return (
    <div className="mx-auto max-w-3xl space-y-8 sm:space-y-10">
      <section className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
        <div>
          <h1 className="display-title text-5xl leading-none text-emerald-950 sm:text-6xl">Kaghaz AI</h1>
          <p className="mt-3 max-w-lg text-base leading-relaxed text-stone-600 sm:text-lg">
            Understand your bills, rent agreements, and bank statements in simple Urdu.
          </p>
        </div>
        <p className="urdu justify-self-start text-emerald-900 sm:justify-self-end" lang="ur" dir="rtl">
          اپنے کاغذات آسان اردو میں سمجھیں۔
        </p>
      </section>

      <section className="surface p-4 sm:p-7" aria-labelledby="upload-heading">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
          <h2 id="upload-heading" className="text-xl font-bold text-emerald-950">Upload a document</h2>
          <Link href="/documents/sample" className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-800 hover:underline">
            See a sample bill <Icon name="arrow" className="size-4" />
          </Link>
        </div>
        <Upload />
        <p className="mt-4 text-xs leading-relaxed text-stone-600">
          Your file is stored on your Kaghaz server and sent to the AI provider configured on that server for reading.
        </p>
      </section>

      <section aria-labelledby="steps-heading">
        <h2 id="steps-heading" className="text-xl font-bold text-emerald-950">How it works</h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {steps.map(({ icon, title, text }) => (
            <li key={title} className="surface flex items-start gap-3 p-4 sm:block">
              <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-emerald-50 text-emerald-800">
                <Icon name={icon} />
              </span>
              <div className="sm:mt-3">
                <h3 className="font-semibold text-emerald-950">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-stone-600">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

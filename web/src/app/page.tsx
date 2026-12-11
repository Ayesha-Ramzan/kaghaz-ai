import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Upload } from "@/components/Upload";
import { t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";

export default async function Home() {
  const locale = await getLocale();
  const steps = [
    { key: "1", icon: "upload", title: t(locale, "home.step1.title"), text: t(locale, "home.step1.text") },
    { key: "2", icon: "check", title: t(locale, "home.step2.title"), text: t(locale, "home.step2.text") },
    { key: "3", icon: "bell", title: t(locale, "home.step3.title"), text: t(locale, "home.step3.text") },
  ] as const;

  return (
    <div className="mx-auto max-w-3xl space-y-8 sm:space-y-10">
      <section className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
        <div>
          <h1 className="display-title text-5xl leading-none text-emerald-950 sm:text-6xl">Kaghaz AI</h1>
          <p className="mt-3 max-w-lg text-base leading-relaxed text-stone-600 sm:text-lg">
            {t(locale, "home.tagline")}
          </p>
        </div>
        <p className="urdu justify-self-start text-emerald-900 sm:justify-self-end" lang="ur" dir="rtl">
          {t(locale, "home.urduTagline")}
        </p>
      </section>

      <section className="surface p-4 sm:p-7" aria-labelledby="upload-heading">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
          <h2 id="upload-heading" className="text-xl font-bold text-emerald-950">{t(locale, "home.upload")}</h2>
          <Link href="/documents/sample" className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-800 hover:underline">
            {t(locale, "home.sample")} <Icon name="arrow" className="size-4" />
          </Link>
        </div>
        <Upload />
        <p className="mt-4 text-xs leading-relaxed text-stone-600">{t(locale, "home.storageNote")}</p>
      </section>

      <section aria-labelledby="steps-heading">
        <h2 id="steps-heading" className="text-xl font-bold text-emerald-950">{t(locale, "home.howItWorks")}</h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {steps.map(({ key, icon, title, text }) => (
            <li key={key} className="surface flex items-start gap-3 p-4 sm:block">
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

import { HomeUpload } from "@/components/HomeUpload";
import { Icon } from "@/components/Icon";
import { documentType } from "@/lib/bill";
import { isRtl, t } from "@/lib/i18n";
import { getLocale } from "@/lib/server-locale";

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ document?: string | string[]; type?: string | string[] }>;
}) {
  const [locale, { document, type }] = await Promise.all([getLocale(), searchParams]);
  const activeId = typeof document === "string" && /^[1-9]\d{0,14}$/.test(document)
    ? Number(document)
    : null;
  const direction = isRtl(locale) ? "rtl" : "ltr";
  const steps = [
    { key: "1", icon: "upload", title: t(locale, "home.step1.title"), text: t(locale, "home.step1.text") },
    { key: "2", icon: "check", title: t(locale, "home.step2.title"), text: t(locale, "home.step2.text") },
    { key: "3", icon: "bell", title: t(locale, "home.step3.title"), text: t(locale, "home.step3.text") },
  ] as const;

  return (
    <div dir="ltr" className="mx-auto max-w-4xl space-y-6">
      <section className="page-banner grid gap-4 p-5 sm:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] sm:items-center sm:p-6">
        <div lang="en">
          <h1 className="display-title text-[2.75rem] leading-none text-emerald-950 sm:text-6xl">Kaghaz AI</h1>
          <p className="mt-3 max-w-lg text-base leading-relaxed text-stone-600 sm:text-lg">
            {t("en", "home.tagline")}
          </p>
        </div>
        <p className="urdu justify-self-start text-emerald-900 sm:justify-self-end sm:border-s sm:border-emerald-900/12 sm:ps-5" lang="ur" dir="rtl">
          {t("ur", "home.urduTagline")}
        </p>
      </section>

      <HomeUpload activeId={activeId} preferredType={typeof type === "string" ? documentType(type) ?? undefined : undefined} />

      <section dir={direction} aria-labelledby="steps-heading">
        <h2 id="steps-heading" className="text-xl font-bold text-emerald-950">{t(locale, "home.howItWorks")}</h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-3">
          {steps.map(({ key, icon, title, text }) => (
            <li key={key} className="surface flex items-start gap-3 p-4 sm:block sm:p-5">
              <span className="icon-tile size-9">
                <Icon name={icon} className="size-4" />
              </span>
              <div className="sm:mt-3">
                <h3 className="text-sm font-semibold text-emerald-950">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-stone-600">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

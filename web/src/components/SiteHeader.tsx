"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "./Icon";
import { LanguageMenu } from "./LanguageMenu";
import { useTranslate } from "./LanguageProvider";

export function SiteHeader() {
  const path = usePathname();
  const translate = useTranslate();
  const links = [
    { href: "/", label: translate("nav.upload"), icon: "upload", active: path === "/" },
    { href: "/history", label: translate("nav.history"), icon: "history", active: path === "/history" },
  ] as const;
  return (
    <header className="border-b border-stone-200 bg-white">
      <div className="site-width flex min-h-17 items-center justify-between gap-2">
        <Link href="/" className="flex shrink-0 items-center gap-2 font-bold tracking-tight text-emerald-950">
          <span className="grid size-9 place-items-center rounded-xl bg-emerald-900 text-white">
            <Icon name="paper" />
          </span>
          <span>Kaghaz AI</span>
          <span className="urdu brand-urdu hidden text-emerald-800 min-[380px]:inline" dir="rtl" lang="ur">کاغذ</span>
        </Link>
        <div className="flex items-center gap-0.5 sm:gap-1">
          <nav aria-label={translate("nav.main")} className="flex gap-0.5 sm:gap-2">
            {links.map(({ href, label, icon, active }) => (
              <Link key={href} href={href} aria-current={active ? "page" : undefined}
                className={`flex items-center gap-1.5 rounded-lg px-2 py-2.5 text-sm font-semibold sm:px-3 ${active
                  ? "bg-emerald-100 text-emerald-950" : "text-stone-600 hover:bg-stone-100"}`}>
                <Icon name={icon} className="hidden size-4 sm:block" />
                {label}
              </Link>
            ))}
          </nav>
          <LanguageMenu />
        </div>
      </div>
    </header>
  );
}

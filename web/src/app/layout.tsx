import type { Metadata } from "next";
import Link from "next/link";
import "@fontsource-variable/noto-nastaliq-urdu";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kaghaz AI",
  description: "Understand your bills in simple Urdu",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-stone-50 text-stone-900 antialiased">
        <header className="border-b border-stone-200 bg-white px-4 py-3">
          <Link href="/" className="text-lg font-bold text-emerald-900">
            Kaghaz AI
          </Link>
        </header>
        <main className="mx-auto max-w-5xl p-4">{children}</main>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { Noto_Nastaliq_Urdu } from "next/font/google";
import Link from "next/link";
import "./globals.css";

// Downloaded at build time and served by us: no request to Google from the user's phone.
const urdu = Noto_Nastaliq_Urdu({ subsets: ["arabic"], variable: "--font-urdu" });

export const metadata: Metadata = {
  title: "Kaghaz AI",
  description: "Understand your bills in simple Urdu",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={urdu.variable}>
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

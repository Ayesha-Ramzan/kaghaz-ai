import type { Metadata } from "next";
import { SiteHeader } from "@/components/SiteHeader";
import "@fontsource-variable/noto-nastaliq-urdu";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kaghaz AI",
  description: "Understand your bills in simple Urdu",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-(--page-bg) text-stone-900 antialiased">
        <SiteHeader />
        <main className="site-width flex-1 pt-7 pb-12 sm:pt-10">{children}</main>
        <footer className="border-t border-stone-200 py-4">
          <p className="site-width text-center text-xs text-stone-600">Your documents are stored on your Kaghaz server.</p>
        </footer>
      </body>
    </html>
  );
}

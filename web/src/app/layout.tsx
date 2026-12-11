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
      <body className="min-h-screen bg-[#f7f7f1] text-stone-900 antialiased">
        <SiteHeader />
        <main className="site-width pt-7 pb-12 sm:pt-10">{children}</main>
      </body>
    </html>
  );
}

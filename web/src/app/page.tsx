import Link from "next/link";
import { Upload } from "@/components/Upload";

export default function Home() {
  return (
    <div className="mx-auto max-w-lg space-y-4">
      <h1 className="text-2xl font-bold">Upload a document</h1>
      <p dir="rtl" lang="ur" className="urdu">
        اپنی دستاویز اپلوڈ کریں
      </p>
      <Upload />
      <p className="text-sm text-stone-600">
        Your document is stored on your Kaghaz server. To read bill details, it is sent to the AI
        provider set up on that server.
      </p>
      <Link href="/documents/sample" className="inline-block py-2 text-emerald-900 underline">
        See a sample bill
      </Link>
    </div>
  );
}

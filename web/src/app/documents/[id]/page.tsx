import { notFound } from "next/navigation";
import Link from "next/link";
import { DocumentStatus } from "@/components/DocumentStatus";
import { Icon } from "@/components/Icon";
import { SampleDocument } from "@/components/SampleDocument";

export default async function DocumentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (id !== "sample" && !/^\d{1,15}$/.test(id)) notFound();
  return (
    <div className="mx-auto max-w-3xl">
      <Link href="/history" className="mb-4 inline-flex items-center gap-2 text-sm font-semibold text-emerald-800 hover:underline">
        <Icon name="back" className="size-4" /> Back to History
      </Link>
      {id === "sample" ? <SampleDocument /> : <DocumentStatus key={id} id={Number(id)} />}
    </div>
  );
}

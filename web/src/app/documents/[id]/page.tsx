import { notFound } from "next/navigation";
import { DocumentStatus } from "@/components/DocumentStatus";
import { SampleDocument } from "@/components/SampleDocument";

export default async function DocumentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (id === "sample") return <SampleDocument />;
  if (!/^\d{1,15}$/.test(id)) notFound();
  return <DocumentStatus key={id} id={Number(id)} />;
}

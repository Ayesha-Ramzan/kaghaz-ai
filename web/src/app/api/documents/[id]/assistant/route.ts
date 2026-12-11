import { proxyQuestion } from "@/lib/proxy";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  return proxyQuestion(request, (await params).id, "assistant");
}

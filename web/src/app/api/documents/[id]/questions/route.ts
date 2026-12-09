import { proxyQuestion } from "@/lib/proxy";

export async function POST(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  return proxyQuestion(request, id);
}

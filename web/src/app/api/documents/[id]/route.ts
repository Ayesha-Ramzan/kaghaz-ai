import { proxyDocument } from "@/lib/proxy";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  return proxyDocument((await params).id);
}

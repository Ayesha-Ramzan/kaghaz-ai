import { proxyDocumentPage, proxyUpload } from "@/lib/proxy";

export const GET = (request: Request) => proxyDocumentPage(request);
export const POST = (request: Request) => proxyUpload(request);

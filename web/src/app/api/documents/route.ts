import { proxyUpload } from "@/lib/proxy";

export const POST = (request: Request) => proxyUpload(request);

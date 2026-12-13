import { encodePath, proxyToApi } from '../../../lib/api-proxy';

// Same-origin /api/* -> FastAPI /api/* (see lib/api-proxy.ts). /api/health
// has its own dedicated route because FastAPI serves it at /health.
export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

async function handler(req: Request, { params }: { params: { path: string[] } }) {
  const path = encodePath(params.path);
  if (path === null) {
    return Response.json(
      { detail: 'Invalid path' },
      { status: 400, headers: { 'Cache-Control': 'no-store' } },
    );
  }
  // No cold-start retries here: mutations must never be replayed blindly.
  return proxyToApi(req, `/api/${path}`);
}

export const GET = handler;
export const HEAD = handler;
export const POST = handler;
export const PUT = handler;
export const PATCH = handler;
export const DELETE = handler;

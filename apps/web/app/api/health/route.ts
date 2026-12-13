import { proxyToApi } from '../../../lib/api-proxy';

// Browser GET /api/health -> FastAPI GET /health (liveness). This is the one
// request that is safe to retry while a sleeping API service wakes up: it is
// idempotent and changes nothing. See lib/api-proxy.ts.
export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request) {
  return proxyToApi(req, '/health', { coldStartRetries: 2 });
}

export async function HEAD(req: Request) {
  return proxyToApi(req, '/health');
}

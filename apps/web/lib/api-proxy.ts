// One-origin reverse proxy: the browser only ever calls relative /api/*
// URLs on this Next.js origin, and this server-only code forwards them to
// the FastAPI service over a private network (Railway) or localhost (dev).
//
// A route handler, not next.config rewrites(): the Next 14.2.5 rewrite
// proxy has a 30s timeout (fatal for SSE), rewrites are evaluated at build
// time when the private domain may not exist, and a handler lets us stream
// the upstream body unbuffered, pass each Set-Cookie through individually,
// and read the upstream URL at request runtime.
//
// MAGO_API_INTERNAL_URL is server-only (no NEXT_PUBLIC_ prefix): it is never
// baked into the browser bundle. Production fails closed when it is missing.
//
// Client IP collapse, on purpose: X-Forwarded-For is NOT forwarded and the
// API trusts no proxy IP headers. A forwarded header the API cannot verify
// is spoofable, and Railway private IPs are not a stable allowlist. So the
// API's in-memory per-IP buckets see one client (this proxy) and are shared
// by everyone. That is acceptable for the single-tester proof only; the
// persistent per-session and global SQLite quotas still apply unchanged.
// Multi-user use needs a verified client-IP channel first (docs/RAILWAY_PROOF.md).

const MAX_BODY_BYTES = 128 * 1024; // chat message cap is 8000 chars

const REQUEST_HEADERS = [
  'cookie',
  'x-csrf-token',
  'content-type',
  'origin', // FastAPI validates Origin on mutations; forward it unchanged
  'accept',
  'accept-language',
] as const;

// Allowlist, so hop-by-hop headers (connection, transfer-encoding,
// keep-alive, te, trailer, upgrade), content-length and content-encoding
// can never leak through and mismatch the streamed body.
const RESPONSE_HEADERS = [
  'content-type',
  'cache-control',
  'retry-after',
  'location',
  'allow',
  'vary',
  'www-authenticate',
  'x-accel-buffering', // SSE: keep intermediaries from buffering
  'x-content-type-options',
  'x-frame-options',
  'referrer-policy',
  'content-security-policy',
  'strict-transport-security',
  'permissions-policy',
] as const;

function jsonError(status: number, detail: string): Response {
  return Response.json(
    { detail },
    { status, headers: { 'Cache-Control': 'no-store' } },
  );
}

function upstreamBase(): URL | null {
  const raw = process.env.MAGO_API_INTERNAL_URL;
  if (!raw) {
    if (process.env.NODE_ENV === 'production') return null; // fail closed
    return new URL('http://localhost:8000');
  }
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }
  // An origin only: no credentials, path, query or fragment to smuggle.
  if (
    (url.protocol !== 'http:' && url.protocol !== 'https:') ||
    url.username ||
    url.password ||
    (url.pathname !== '/' && url.pathname !== '') ||
    url.search ||
    url.hash
  ) {
    return null;
  }
  return url;
}

/** Encode already-decoded route segments; reject dot/empty/NUL segments. */
export function encodePath(segments: string[]): string | null {
  if (!segments.length) return null;
  const encoded: string[] = [];
  for (const segment of segments) {
    if (!segment || segment === '.' || segment === '..' || segment.includes('\0')) {
      return null;
    }
    // encodeURIComponent re-encodes '/', '\', ':', '@' etc., so a decoded
    // %2F inside a segment stays inside that segment upstream.
    encoded.push(encodeURIComponent(segment));
  }
  return encoded.join('/');
}

async function readBodyCapped(req: Request): Promise<ArrayBuffer | 'too-large' | undefined> {
  const declared = Number(req.headers.get('content-length'));
  if (Number.isFinite(declared) && declared > MAX_BODY_BYTES) return 'too-large';
  if (!req.body) return undefined;
  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > MAX_BODY_BYTES) {
      await reader.cancel().catch(() => {});
      return 'too-large';
    }
    chunks.push(value);
  }
  if (total === 0) return undefined; // e.g. bodyless POST rewind
  const body = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body.buffer;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Forward one request to `upstreamPath` (already encoded, leading slash).
 *
 * `coldStartRetries` is only ever non-zero for the idempotent GET health
 * check: on Railway the API may be asleep and the first private-network
 * request can fail while it wakes. Mutations are never retried here — chat,
 * conversation create and rewind could duplicate work or burn quota, and
 * even POST /api/session is not idempotent (a request that did arrive mints
 * a session and consumes the session-create limit, so a blind retry could
 * mint orphans). The user pressing send again is the retry for those.
 */
export async function proxyToApi(
  req: Request,
  upstreamPath: string,
  opts: { coldStartRetries?: number } = {},
): Promise<Response> {
  const base = upstreamBase();
  if (!base) {
    return jsonError(500, 'API upstream is not configured');
  }
  const incoming = new URL(req.url);
  const target = new URL(upstreamPath + incoming.search, base);
  if (target.origin !== base.origin) {
    return jsonError(400, 'Invalid path'); // SSRF guard: never leave the API origin
  }

  const headers = new Headers();
  for (const name of REQUEST_HEADERS) {
    const value = req.headers.get(name);
    if (value) headers.set(name, value);
  }
  headers.set('accept-encoding', 'identity'); // never compress/buffer SSE

  let body: ArrayBuffer | undefined;
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    const read = await readBodyCapped(req);
    if (read === 'too-large') return jsonError(413, 'Request body too large');
    body = read;
  }

  const retries = req.method === 'GET' ? (opts.coldStartRetries ?? 0) : 0;
  let upstream: Response | null = null;
  for (let attempt = 0; ; attempt++) {
    try {
      upstream = await fetch(target, {
        method: req.method,
        headers,
        body,
        cache: 'no-store',
        redirect: 'manual', // pass 3xx + Location through, keep headers
        signal: req.signal, // browser disconnect cancels the API stream
      });
    } catch (err) {
      if (req.signal.aborted || (err instanceof Error && err.name === 'AbortError')) {
        return new Response(null, { status: 499 });
      }
      upstream = null;
    }
    const wakeable = upstream === null || upstream.status === 502 || upstream.status === 503;
    if (!wakeable || attempt >= retries) break;
    await upstream?.body?.cancel().catch(() => {});
    await sleep(1500 * (attempt + 1));
    if (req.signal.aborted) return new Response(null, { status: 499 });
  }
  if (!upstream) {
    return jsonError(
      502,
      'The assistant is waking up or temporarily unavailable. Please try again in a moment.',
    );
  }

  const responseHeaders = new Headers();
  for (const name of RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  // Each cookie separately: joining them would corrupt attributes.
  const cookies =
    typeof upstream.headers.getSetCookie === 'function'
      ? upstream.headers.getSetCookie()
      : [];
  if (cookies.length) {
    for (const cookie of cookies) responseHeaders.append('set-cookie', cookie);
  } else {
    const single = upstream.headers.get('set-cookie');
    if (single) responseHeaders.set('set-cookie', single);
  }

  const noBody = req.method === 'HEAD' || upstream.status === 204 || upstream.status === 304;
  return new Response(noBody ? null : upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

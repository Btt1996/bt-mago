'use client';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import {
  AppShell,
  ChatHeader,
  Composer,
  ConversationNav,
  EmptyState,
  MessageActions,
  MessageBubble,
  MobileDrawer,
  StatusBanner,
  ThinkingIndicator,
  type LanguageCode,
  type MessageRole,
  type ProviderState,
} from './components';

// One origin: the browser only calls relative /api/* URLs. The Next.js
// server proxies them to FastAPI (lib/api-proxy.ts); no API URL, private
// domain or localhost address ever reaches the browser bundle.
type Msg = { role: MessageRole; content: string };
// serverId (AUD-005 fix): the API-side conversation id that carries the model's
// multi-turn context. Created lazily on first send, stored with the local
// record, and sent with every /api/chat/stream request for this conversation.
type Conv = { id: string; title: string; serverId?: string; messages: Msg[] };
// Direction is dir="auto" (first strong character), never "contains any
// Arabic": an English gate reply citing برشا was rendered fully RTL, with
// punctuation scrambled to line starts (seen in the 2026-12-12 smoke).
//
// Adjudication (frontend team): dir="auto" goes on TOP-LEVEL Markdown blocks
// only, in markup, not unicode-bidi:plaintext in CSS. Plaintext is visual
// only, so :dir(rtl) fonts, list markers and logical properties would never
// follow the text. Nested items (li, cells, quoted paragraphs) inherit their
// block's direction instead of each guessing again. Code is always LTR.
const DIRECTION_BLOCKS = new Set(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'blockquote', 'table']);
function rehypeBlockDirection() {
  return (tree: any) => {
    const visit = (node: any, topLevel: boolean) => {
      if (node.type === 'element') {
        node.properties = node.properties || {};
        if (node.tagName === 'pre' || node.tagName === 'code') node.properties.dir = 'ltr';
        else if (topLevel && DIRECTION_BLOCKS.has(node.tagName)) node.properties.dir = 'auto';
      }
      for (const child of node.children || []) visit(child, node.type === 'root');
    };
    visit(tree, false);
  };
}
// A real <table> inside a scrollable wrapper, not display:block on the table
// (which loses table semantics for assistive technology).
const markdownComponents = {
  table: ({ node, ...props }: any) => (<div className="mg-table-wrap"><table {...props} /></div>),
};

export default function Page() {
  const [convs, setConvs] = useState<Conv[]>([]);
  const [active, setActive] = useState<string>('');
  const [input, setInput] = useState('');
  const [lang, setLang] = useState<LanguageCode>('auto');
  // One request at a time, tracked explicitly: which conversation it belongs
  // to, and whether the empty assistant message has been appended yet. The
  // pre-phase (session, conversation, rewind) must show the thinking
  // indicator without marking the PREVIOUS reply as streaming.
  const [request, setRequest] = useState<{ convId: string; appended: boolean } | null>(null);
  const busy = request !== null;
  const [provider, setProvider] = useState('');
  const [err, setErr] = useState('');
  const [note, setNote] = useState('');
  const [navOpen, setNavOpen] = useState(false); // AUD-019 mobile drawer
  const [announcement, setAnnouncement] = useState(''); // completed reply, once
  const [copiedKey, setCopiedKey] = useState('');

  const scrollRef = useRef<HTMLDivElement>(null);
  const pinnedToBottom = useRef(true);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const openButtonRef = useRef<HTMLButtonElement>(null);
  const wasNavOpen = useRef(false);
  const navOpenRef = useRef(false);
  const copyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => { navOpenRef.current = navOpen; }, [navOpen]);

  const serverIds = useRef<Record<string, string>>({});
  // AUD-007: the session token itself is an HttpOnly cookie and is never
  // visible to this code. Only the derived CSRF token is kept, in memory.
  const csrfToken = useRef('');
  const sessionPromise = useRef<Promise<void> | null>(null);

  async function ensureSession(): Promise<void> {
    if (csrfToken.current) return;
    if (!sessionPromise.current) {
      sessionPromise.current = (async () => {
        const r = await fetch('/api/session', { method: 'POST', credentials: 'include' });
        if (!r.ok) throw new Error(`API ${r.status} — could not start an anonymous session. The assistant may be waking up; please try again in a moment.`);
        csrfToken.current = (await r.json()).csrf_token as string;
      })().finally(() => { sessionPromise.current = null; });
    }
    return sessionPromise.current;
  }

  async function apiFetch(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
    await ensureSession();
    const headers = new Headers(init.headers);
    if ((init.method || 'GET') !== 'GET') headers.set('X-CSRF-Token', csrfToken.current);
    const r = await fetch(path, { ...init, headers, credentials: 'include' });
    if (r.status === 401 && retry) {
      // Expired/revoked anonymous session: mint a new one once. Old server
      // conversation ids then 404 and the existing path discloses context loss.
      csrfToken.current = '';
      return apiFetch(path, init, false);
    }
    return r;
  }

  useEffect(() => {
    try {
      const s = JSON.parse(localStorage.getItem('mago-convs') || '[]');
      setConvs(s);
      if (s[0]) setActive(s[0].id);
      for (const c of s) if (c.serverId) serverIds.current[c.id] = c.serverId;
    } catch {}
  }, []);

  // Audit fix (MAGO-AUD-008): the header previously hardcoded "Demo provider"
  // even when the API was serving a live model. Show the real provider.
  useEffect(() => {
    fetch('/api/health')
      .then(r => r.json())
      .then(j => setProvider(j.provider || ''))
      .catch(() => setProvider(''));
  }, []);

  useEffect(() => {
    localStorage.setItem('mago-convs', JSON.stringify(convs));
  }, [convs]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const onScroll = () => {
      const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
      pinnedToBottom.current = distanceFromBottom < 120;
    };
    el.addEventListener('scroll', onScroll, { passive: true });
    return () => el.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    pinnedToBottom.current = true;
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [active]);

  useEffect(() => {
    if (!pinnedToBottom.current) return;
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [convs, request, err, note]);

  // The drawer is a mobile control: growing past the breakpoint closes it
  // instead of leaving a hidden modal holding the scroll lock and focus trap.
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 768px)');
    const onChange = () => { if (mq.matches) setNavOpen(false); };
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    if (!navOpen) {
      if (wasNavOpen.current) {
        wasNavOpen.current = false;
        // Return focus to the button that opened it, unless it no longer
        // exists on screen (closed by crossing to the desktop layout).
        if (window.innerWidth < 768) openButtonRef.current?.focus();
      }
      return;
    }
    wasNavOpen.current = true;
    // Lock the body AND the real scroller, the message container.
    const scroller = scrollRef.current;
    const prevBodyOverflow = document.body.style.overflow;
    const prevScrollOverflow = scroller?.style.overflow ?? '';
    document.body.style.overflow = 'hidden';
    if (scroller) scroller.style.overflow = 'hidden';

    const raf = requestAnimationFrame(() => {
      closeButtonRef.current?.focus();
    });

    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        setNavOpen(false);
        return;
      }
      if (e.key === 'Tab' && panelRef.current) {
        const focusables = panelRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey) {
          if (document.activeElement === first || !panelRef.current.contains(document.activeElement)) {
            e.preventDefault();
            last.focus();
          }
        } else if (document.activeElement === last || !panelRef.current.contains(document.activeElement)) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevBodyOverflow;
      if (scroller) scroller.style.overflow = prevScrollOverflow;
    };
  }, [navOpen]);

  const conv = convs.find(c => c.id === active);

  function newConv() {
    const c: Conv = { id: Date.now().toString(), title: 'New conversation', messages: [] as Msg[] };
    setConvs([c, ...convs]);
    setActive(c.id);
    setErr('');
    setNote('');
    setNavOpen(false);
  }

  function selectConv(id: string) {
    setActive(id);
    setNavOpen(false);
  }

  function update(id: string, messages: Msg[]) {
    setConvs(cs => cs.map(c => c.id === id ? { ...c, messages, title: c.messages.length ? c.title : (messages[0]?.content.slice(0, 32) || c.title) } : c));
  }

  // AUD-005 fix: obtain (once) and remember the server-side conversation id for
  // a local conversation. Throws on failure — the caller surfaces the error and
  // aborts the send rather than silently falling back to context-free mode.
  async function ensureServerId(c: Conv): Promise<string> {
    const known = c.serverId || serverIds.current[c.id];
    if (known) return known;
    const r = await apiFetch('/api/conversations', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: c.title }) });
    if (!r.ok) throw new Error(`API ${r.status} — could not create a server conversation. The assistant may be waking up; please try again in a moment.`);
    const sid = (await r.json()).id as string;
    serverIds.current[c.id] = sid;
    setConvs(cs => cs.map(x => x.id === c.id ? { ...x, serverId: sid } : x));
    return sid;
  }

  function forgetServerId(c: Conv) {
    delete serverIds.current[c.id];
    setConvs(cs => cs.map(x => x.id === c.id ? { ...x, serverId: undefined } : x));
  }

  async function send(regen = false) {
    // AUD-026: previously, with no conversation selected (fresh start), Send
    // silently did nothing. Create the local conversation synchronously.
    let target = convs.find(c => c.id === active) || conv;
    if (!target) {
      target = { id: Date.now().toString(), title: 'New conversation', messages: [] as Msg[] };
      setConvs(cs => [target as Conv, ...cs]);
      setActive(target.id);
    }
    let msgs = [...target.messages];
    let text = input.trim();
    if (regen) {
      const lastUser = [...msgs].reverse().find(m => m.role === 'user');
      if (!lastUser) return;
      text = lastUser.content;
      msgs = msgs.slice(0, msgs.lastIndexOf(lastUser));
    }
    if (!text) return;
    // Sending jumps to your own message, even if you had scrolled up to read.
    pinnedToBottom.current = true;
    // Focus is only handed back to the composer if it started in the composer
    // or on the message action that this request disables, and the user has
    // not since moved it somewhere deliberate. Never steal it.
    const startedIn = document.activeElement as HTMLElement | null;
    const returnFocus = !!startedIn?.closest?.('.mg-composer, .mg-actions');
    const finish = () => {
      setRequest(null);
      const now = document.activeElement;
      if (returnFocus && !navOpenRef.current && (!now || now === document.body || now === textareaRef.current)) {
        textareaRef.current?.focus();
      }
    };
    setRequest({ convId: target.id, appended: false }); setErr(''); setNote(''); setAnnouncement('');
    // Resolve the server conversation BEFORE touching local state: if the API
    // is unreachable we abort with the error visible and the input intact.
    let sid: string;
    const hadServerId = !!(target.serverId || serverIds.current[target.id]);
    try { sid = await ensureServerId(target); }
    catch (e: any) { setErr(e.message || 'Could not reach the API'); finish(); return; }
    if (regen && hadServerId) {
      // Drop the last exchange server-side too, so the re-send is a genuine
      // regeneration and not a duplicated pair in the model's context.
      try {
        const rw = await apiFetch(`/api/conversations/${sid}/rewind`, { method: 'POST' });
        if (rw.status === 404) { // conversation is gone or belonged to an expired session
          forgetServerId(target);
          sid = await ensureServerId({ ...target, serverId: undefined });
          setNote('The API no longer has this conversation for this anonymous session (it may have expired or been deleted). A fresh server conversation was started — the model no longer sees the earlier messages.');
        } else if (!rw.ok) throw new Error(`API ${rw.status} — could not rewind the server conversation`);
      } catch (e: any) { setErr(e.message || 'Regenerate failed'); finish(); return; }
    }
    setInput('');
    msgs = [...msgs, { role: 'user', content: text }, { role: 'assistant', content: '' }];
    setRequest({ convId: target.id, appended: true });
    update(target.id, msgs);
    try {
      const doFetch = (id: string) => apiFetch('/api/chat/stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: text, language: lang, conversation_id: id }) });
      let r = await doFetch(sid);
      if (r.status === 404) {
        // Server-id loss (expired/deleted conversation or session):
        // recreate ONCE and tell the user context was lost — never silently
        // continue in context-free mode.
        forgetServerId(target);
        sid = await ensureServerId({ ...target, serverId: undefined });
        setNote('The API no longer has this conversation for this anonymous session (it may have expired or been deleted). A fresh server conversation was started — the model no longer sees the earlier messages.');
        r = await doFetch(sid);
      }
      if (!r.ok || !r.body) throw new Error(`API ${r.status} — the assistant is waking up or temporarily unavailable. Please try again in a moment.`);
      const reader = r.body.getReader(); const dec = new TextDecoder(); let acc = ''; let buf = '';
      // Audit fix (MAGO-AUD-009): decode with stream:true and keep the partial
      // line tail in `buf` — previously a frame split across TCP chunks (or a
      // multi-byte Arabic char split across chunks) was silently dropped.
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop() || '';
        for (const line of lines) {
          // Only data: frames count; SSE heartbeat comments (": keepalive")
          // and blank lines are ignored here.
          if (!line.startsWith('data: ')) continue;
          let j: any = null;
          try { j = JSON.parse(line.slice(6)); } catch { continue; }
          if (j.token) {
            acc += j.token;
            update(target.id, [...msgs.slice(0, -1), { role: 'assistant', content: acc }]);
          }
          if (j.error) throw new Error(j.error);
        }
      }
      if (!acc) throw new Error('Empty response from API');
      // One polite announcement of the finished reply, not a token stream.
      setAnnouncement(acc);
    } catch (e: any) {
      setErr(e.message || 'Request failed');
      update(target.id, msgs.slice(0, -1));
    } finally {
      finish();
    }
  }

  function handleComposerKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!busy && input.trim()) {
        send();
      }
    }
  }

  async function copyMessage(key: string, content: string) {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedKey(key);
      if (copyTimer.current) clearTimeout(copyTimer.current);
      copyTimer.current = setTimeout(() => setCopiedKey(''), 2000);
    } catch { /* no clipboard permission: leave the label alone, claim nothing */ }
  }

  const providerState: ProviderState = !provider ? 'loading' : provider === 'demo' ? 'demo' : 'named';
  const providerText = provider
    ? `Provider: ${provider}${provider === 'demo' ? ' — connect a model key in the API for live answers' : ''}`
    : 'Provider: …';

  const messages = conv?.messages ?? [];
  const lastIndex = messages.length - 1;
  const requestHere = request && conv && request.convId === conv.id ? request : null;
  const last = messages[lastIndex];
  // Thinking covers the whole wait: the pre-phase before anything is appended,
  // and the appended-but-empty wait for the first token.
  const waiting = !!requestHere && (!requestHere.appended || (last?.role === 'assistant' && last.content === ''));

  return (
    <AppShell
      scrollRef={scrollRef}
      navigation={
        <ConversationNav
          conversations={convs}
          activeId={active}
          idPrefix="desktop-nav"
          onNewConversation={newConv}
          onSelect={selectConv}
        />
      }
      drawer={
        <MobileDrawer
          open={navOpen}
          onClose={() => setNavOpen(false)}
          id="mago-drawer"
          panelRef={panelRef}
          closeButtonRef={closeButtonRef}
        >
          <ConversationNav
            conversations={convs}
            activeId={active}
            idPrefix="drawer-nav"
            onNewConversation={newConv}
            onSelect={selectConv}
          />
        </MobileDrawer>
      }
      header={
        <ChatHeader
          language={lang}
          onLanguageChange={setLang}
          providerText={providerText}
          providerState={providerState}
          navigationOpen={navOpen}
          onOpenNavigation={() => setNavOpen(true)}
          drawerId="mago-drawer"
          openButtonRef={openButtonRef}
        />
      }
      composer={
        <Composer
          value={input}
          busy={busy}
          onValueChange={setInput}
          onSubmit={() => { if (!busy && input.trim()) send(); }}
          onKeyDown={handleComposerKeyDown}
          textareaRef={textareaRef}
        />
      }
    >
      {messages.length === 0 && !requestHere ? <EmptyState /> : null}
      {messages.map((m, i) => {
        const isLast = i === lastIndex;
        // The empty assistant message of the live request is the thinking
        // indicator, not a bubble.
        if (requestHere?.appended && isLast && m.role === 'assistant' && m.content === '') return null;
        const streaming = !!requestHere?.appended && isLast && m.role === 'assistant' && m.content !== '';
        const unfinished = m.role === 'assistant' && m.content === '';
        const key = `${conv?.id ?? 'conv'}-${i}`;
        return (
          <MessageBubble
            key={key}
            role={m.role}
            streaming={streaming}
            actions={
              m.role === 'assistant' && !streaming && (m.content || isLast) ? (
                <MessageActions
                  onCopy={m.content ? () => copyMessage(key, m.content) : undefined}
                  onRegenerate={isLast ? () => send(true) : undefined}
                  copyDisabled={busy}
                  regenerateDisabled={busy}
                  copied={copiedKey === key}
                />
              ) : undefined
            }
          >
            {unfinished ? (
              // Persisted mid-request (reload or crash): say so, offer regenerate.
              <p className="mg-unfinished">This reply didn&apos;t finish.</p>
            ) : m.role === 'assistant' ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight, rehypeBlockDirection]} components={markdownComponents}>
                {m.content}
              </ReactMarkdown>
            ) : (
              m.content
            )}
          </MessageBubble>
        );
      })}
      {waiting && <ThinkingIndicator />}
      {note && <StatusBanner kind="note" message={note} />}
      {err && <StatusBanner kind="error" message={err} />}
      <div className="mg-sr-only" aria-live="polite" aria-atomic="true">{announcement}</div>
    </AppShell>
  );
}

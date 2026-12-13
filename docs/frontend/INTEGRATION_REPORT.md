# Frontend team integration (2026-12-12, local only)

Branch `mission6-frontend-team` from `619a067`. Agent K's design components,
globals and design doc (zip, clean boundaries) wired with Hydrogen's
(gemini-4-hydrogen) page/layout, with Muse's adjudication fixes. No
dependency changes, no push, no deployment. Session, CSRF, streaming,
persistence and provider disclosure logic preserved exactly; legacy Tailwind
colours (ink/panel/tyrian/gold) removed after wiring, nothing referenced them.

## Adjudication fixes over the two inputs

- Direction: `unicode-bidi:plaintext` rejected as the sole assistant
  mechanism. A small inline rehype plugin sets `dir="auto"` on top-level
  Markdown blocks only (p, headings, ul, ol, blockquote, table); nested li
  and cells inherit. `dir="ltr"` on code/pre. Arabic font rule widened to
  `:lang(ar),:dir(rtl)`. Textarea keeps plaintext. Assistant container no
  longer forces one direction.
- Tables: real `<table>` in a scrollable `.mg-table-wrap` div via
  react-markdown components, not `display:block`. Blanket small-http-link
  rule removed.
- Drawer is a proper modal: focus trap (Tab and Shift+Tab), focus return to
  the hamburger, scroll lock on body and the message scroll container,
  closes when the viewport crosses to >=768px so no hidden modal holds the
  lock.
- Request tracked explicitly (conversation + appended or not):
  ThinkingIndicator covers the whole busy pre-phase (session, conversation,
  rewind) and the wait for the first token; the previous reply is never
  marked streaming. Busy actions disabled, streaming message has none.
- Persisted empty assistant message renders "This reply didn't finish."
  with Regenerate, instead of a blank bubble.
- One polite live-region announcement of the completed reply, no token spam.
  Copy button confirms "Copied" only on actual clipboard success.
- Focus: handed back to the composer only if it started in the composer or
  the disabled message action and the user has not moved it elsewhere.
  Pinned-to-bottom threshold 120px; sending jumps to your own message.
  No ref assignment during render.

## Verification (all local, demo provider, no keys, temp SQLite)

- `npx tsc --noEmit` and `npm run build`: pass, 189 kB first load.
- API suite: 100 passed. Gate regression: 383/383. Scorer + gate unit:
  38 passed (564 subtests).
- Real browser smoke, headless Chromium, production build, mobile 390x844
  touch + desktop 1280x800: 39/39. Covers demo disclosure, Enter vs
  Shift+Enter, gate reply, HttpOnly cookie, live region, copy confirmation,
  delayed-rewind pre-phase (thinking shown, previous not streaming, actions
  disabled), regenerate, drawer focus/lock/trap/return/backdrop/Escape/
  >=768 close, new/reopen, persistence after reload, Arabic RTL block with
  English LTR block in the same conversation, seeded Markdown (per-block
  dir, li without dir, code LTR, wide table scrolling in wrapper, link not
  shrunk, unfinished fallback), no horizontal overflow anywhere, zero
  external requests.
- Screenshots in `docs/frontend/screenshots/integrated/`, visually inspected:
  mobile-empty, mobile-chat, mobile-arabic, mobile-drawer, mobile-markdown
  (seeded localStorage, not a model reply), desktop.

## Limits

Headless Chromium is not Ahmed's phone: iOS Safari keyboard, safe areas,
real touch, and screen readers untested. Fonts are system substitutions (no
self-hosted Fraunces/Arabic yet), brand mark provisional. Mixed bidi inside
one line still depends on backend text; an Arabic reply's Latin-first sources
list renders LTR as its own block, which reads correctly but is a direction
change mid-reply. Live provider streaming not exercised, only demo/gate and a
delayed rewind. Drawer background is trapped for Tab but not `inert`.


## Board v2 correction (2026-12-12)

Muse's brief to Agent K mistakenly used the superseded warm-paper/coral
system. Verified against `MAGO_COMPLETE.md` section 8 and Ahmed's board
image, the operative brand is board v2. Agent K was not directly reachable
for this correction, so K's components remained the base; exact
`gemini-4-hydrogen` reviewed contrast, native controls, code, banners,
drawer separation and forced colors, and Muse moderated and integrated.

Applied: obsidian `#101014` ground, ivory `#F1E9DC`, muted `#B8AFA3`,
antique gold `#D4AD62` as the single accent, Tyrian `#54205F` and burgundy
`#711F38` only as sidebar/empty-state depth, Mediterranean `#245876`
reserved sparingly and never small text on obsidian. Derived plum-tinted
surfaces are `#19141F`, `#211A2A`, `#2B1833` and code `#0B0B0F`.
Measured contrasts include ivory/obsidian 15.76:1, muted/obsidian 8.77:1,
gold/obsidian 9.0:1, obsidian/gold 9.0:1, muted/empty-gradient worst
sample 5.17:1, danger `#F0A39A` on `#35141D` 8.2:1, and control borders
`#8B7D92` on obsidian 4.92:1. Decorative lines are not used as the only
control boundary. `color-scheme: dark`, native select/options, scrollbars,
gold focus, dashed disabled states and forced-colors boundaries are set.

BrandMark now uses the project site's board v2 SVG geometry (`200x220`):
gold disc, bar with downward point and bold M, no star or arch. Typography
stacks name Playfair Display, Sora, IBM Plex Sans Arabic and Noto Naskh
Arabic. No licensed self-hosted files were present and no runtime Google
Fonts were added, so devices without those families use fallbacks.

Page wiring was not changed. Verification on the corrected code:
TypeScript and production build pass (189 kB first load), API 100 passed,
gate regression 383/383, scorer/gate unit 38 passed, and the real local
headless-Chromium integrated smoke passed 41/41, including explicit board
colors/theme/geometry/font-stack checks and zero external requests. All six
integrated screenshots were regenerated and visually inspected. Limits
remain: not Ahmed's iPhone, no screen-reader or live-provider test, fonts
not self-hosted, drawer background not `inert`, and intra-line bidi still
depends partly on backend text.

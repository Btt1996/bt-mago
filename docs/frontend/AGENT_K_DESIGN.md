# Agent K: MAGO GPT design and handoff (12 December 2026)

> Correction, same day: this report is preserved as Agent K's historical
> handoff, but its warm-paper/coral palette, Fraunces/Inter typography and
> provisional-mark framing came from Muse's mistaken brief. Ahmed's board v2
> had already superseded that system. The integrated frontend was corrected
> to board v2; see `INTEGRATION_REPORT.md`. K's component structure remains
> the base.

## 1. Snapshot confirmed
Commit `619a067442c0396ac8972990f1dc25135106f4d1` per the manifest: web app files, smoke report, four screenshots, nine brand images, the letter. No font files. Manifest hashes were not re-verified.

## 2. Design decision
Warm paper, charcoal text and one coral action. Assistant replies sit directly on the page so long answers, sources and tables read like a document; only the user's words are in a soft block. Identity is carried by the mark, the serif wordmark and a thin gold line beside the demo notice. Coral on paper is only 2.69:1, so it is never small text: it is a fill behind charcoal (5.33:1) or decoration. Links use #964226 (5.82:1). No dark mode proposed. Code blocks stay dark to match the existing Highlight.js theme.

`BrandMark` is a provisional redraw after the Tanit-M references. It is not a final logo.

## 3. Files created or changed
- `apps/web/app/components/`: AppShell, BrandMark, ConversationNav, MobileDrawer, ChatHeader, EmptyState, MessageBubble, MessageActions, ThinkingIndicator, StatusBanner, Composer (.tsx), types.ts, index.ts
- `apps/web/app/globals.css`, `apps/web/tailwind.config.js`
- `docs/frontend/AGENT_K_DESIGN.md`, `docs/frontend/screenshots/agent-k/*.png`

## 4. Component contract (all exported from `app/components`, with `*Props` types)
| Component | Props (? = optional) |
|---|---|
| AppShell | navigation, drawer?, header, children, composer, scrollRef? |
| BrandMark | variant? ('compact' or 'full') |
| ConversationNav | conversations, activeId, idPrefix, onNewConversation, onSelect(id) |
| MobileDrawer | open, onClose, children, id?, panelRef?, closeButtonRef? |
| ChatHeader | language, onLanguageChange, providerText, providerState, navigationOpen, onOpenNavigation, drawerId?, openButtonRef? |
| EmptyState | none |
| MessageBubble | role, children, streaming?, actions? |
| MessageActions | onCopy?, onRegenerate?, copyDisabled?, regenerateDisabled? |
| ThinkingIndicator | none |
| StatusBanner | kind ('note' or 'error'), message |
| Composer | value, busy, onValueChange, onSubmit, onKeyDown, textareaRef? |

Changes from the letter's contract: `providerState` is 'loading', 'named' or 'demo'; the composer is a textarea, so its ref and key event types are `HTMLTextAreaElement`.

## 5. States covered
- [x] In fixture screenshots: empty, no history, long history, active/inactive, drawer, demo provider, user, assistant, streaming partial, thinking, context-loss note, error, busy composer, code, table, citations, Arabic, French, English, Arabizi, mixed direction
- [ ] Styled but not screenshotted: provider loading and named, focus, hover, disabled Copy/Regenerate

## 6. Verification actually run
- `npm ci`, `npm run build`: passed. After removing the fixture route, `npm run build` and `npx tsc --noEmit` passed.
- Headless Chromium 158.0.8127.107. Screenshots at 390x844 and 1280x800.
- Automated check at 320x568, 360x800, 390x844, 430x932, 768x1024, 1280x800, 1440x900: no horizontal overflow in page, header, message area or composer; no visible button, select or textarea under 44x44; no non-localhost requests. Links were not size-checked.
- Composer stops growing at 160px (390x844, 12 lines).

## 7. Screenshots
All in `docs/frontend/screenshots/agent-k/`, all **fixture**, none integrated.

## 8. Known limits
- The components are not wired. `page.tsx` still renders the old markup, which will look broken on the new light styles. **Merge together with Hydrogen's wiring.**
- Fonts substituted: no Fraunces or Arabic web fonts. The test machine has Inter installed; phones without it use their system font, so rendering will differ.
- No iPhone, iOS keyboard, safe-area, screen reader or automated accessibility audit.
- Wide tables and code scroll sideways with no visual cue beyond the clipped edge.
- Mixed bidi inside one line is still imperfect; CSS does not fix backend text isolation.

## 9. Requests to Muse or Hydrogen
- **Decision (direction):** assistant paragraphs and list items use `unicode-bidi: plaintext`, so each takes its own direction. It is visual, but touches direction behaviour. Please approve or reject.
- **Hydrogen:** show ThinkingIndicator instead of an empty assistant bubble; pass the textarea ref; add focus trap, focus return and scroll lock using the drawer refs; decide Enter and Shift+Enter.
- **Hydrogen:** wrap Markdown in the bubble's children; the old `prose` classes are not needed.
- **layout.tsx (Muse to assign):** `viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover', themeColor: '#f0eee6' }`. Without `viewportFit`, safe-area padding has no effect.
- **After wiring:** remove the legacy Tailwind colours (ink, panel, tyrian, gold).
- **Fonts:** approve self-hosted files if Ahmed wants the intended type.

## 10. Boundary confirmation
No changes to `page.tsx`, `layout.tsx`, packages, backend, or deployment. Nothing pushed or published. The only network use was installing from the lockfile. The temporary fixture route was removed.

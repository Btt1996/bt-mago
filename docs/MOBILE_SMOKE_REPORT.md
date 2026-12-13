# Mobile navigation and local browser smoke (2026-12-12)

Step 3 of the approved MAGO sequence. Local only, no push, no deployment,
no provider key, no external calls.

## Defect

MAGO-AUD-019: the sidebar, the only place with New conversation and the
history list, was `hidden md:flex`. On a phone there was no way to start a
new conversation or reopen an old one.

## Fix

One conversation list reused by the desktop sidebar and a mobile drawer.
44px hamburger in the mobile header, drawer with dimmed backdrop, close
button, backdrop tap and Escape all close it, selecting or creating a
conversation closes it, active conversation highlighted. Touch targets at
least 44px, `100dvh`, no horizontal overflow, long words, code and tables
contained, provider label truncates. Desktop layout unchanged.

Second defect found by looking at the smoke screenshots: any message
containing Arabic was forced fully RTL, so an English gate reply citing
برشا rendered with punctuation scrambled to line starts. Direction is now
`dir="auto"` (first strong character). English stays LTR, Arabic is RTL.
Residual: an English gloss list embedded inside an Arabic reply is still
bidi-awkward; fixing that properly means bidi isolates in the API reply
text, not done here.

## Smoke test, real app

API on localhost:8000 with demo provider and all provider keys unset,
temporary SQLite database; production frontend build on localhost:3000;
headless Chromium via playwright-core. Mobile 390x844 touch, desktop
1280x800. 22 of 22 checks passed:

Hamburger visible and 44x44, demo provider shown, no horizontal overflow
at any stage, deterministic Derja gate reply for barcha with sources,
HttpOnly session cookie set, drawer opens with New conversation and
history reachable, backdrop closes, new conversation from drawer, old
conversation reopened from history, Escape closes, persistence after
reload, Arabic gate question answered in the same server conversation
with RTL rendering, English reply with Arabic citation stays LTR, zero
external requests, desktop sidebar visible and hamburger hidden.

Screenshots, visually inspected: `docs/smoke-2026-12-12/mobile-chat.png`,
`mobile-drawer.png`, `mobile-arabic.png`, `desktop.png`.

Limits: headless Chromium is not Ahmed's phone. iOS Safari keyboard,
safe areas and real touch remain untested. Single-line input remains.

## Tests

Frontend production build and type check passed. API suite 100 passed.
Scorer plus gate unit tests 38 passed. Gate regression 383 of 383.

## Approved statistical rule

Recorded the same day in `benchmark/aud030/ACCEPTANCE_2.md`, RUBRIC and
the scorer: exact 250-item manifest enforced in acceptance mode, observed
thresholds hard, Wilson 95% reporting only, observed premise rate at or
below combined false-confidence rate, three runs worst counts, separate
40-item non-Derja regression. Thresholds unchanged, no items created.

# Trautz & Salmen Adventskalender Integration — Design & Plan

> **Errata (2026-12-11, after code review):** This plan describes serving the
> captcha to `ai_task` via `async_get_media_image`. That path does not work
> in HA 2026.x: `ai_task` resolves attachments through
> `media_source.async_resolve_media` and requires a local file path. The
> shipped integration instead writes the captcha to a temp file and resolves
> `media-source://trautz_salmen/<id>` to that path via `PlayMedia(..., path=...)`
> in `media_source.py`.

**Goal:** Custom Home Assistant integration that daily (Dec 1–24) solves the
Adventskalender quiz at https://www.trautz-salmen.de, one entry per configured
account (name + email), captcha and quiz answered by a configurable
`ai_task` entity (image-capable), then submits the powermail form including
the confirmation step.

**Architecture:** Domain service `trautz_salmen.solve` over one config entry
per account. Per account+attempt: fresh cookie session (captcha is
session-bound) → GET door page → parse form/question/captcha → download
captcha PNG → serve it to `ai_task.generate_data` via the integration's own
MediaSource (`media-source://trautz_salmen/<id>`) → POST confirmation → POST
final submit. A trivial UI automation calls the service daily and notifies.

**Site mechanics (verified by live probes, Dec 10):**

- Door URLs: day 1 → `/1`, day 2 → `/2`, day 17 → `/adventskalender/17-1`,
  all others → `/adventskalender/<day>`.
- Form `form[name="field"]` (powermail_form_195), urlencoded POST works.
  13 inputs: `tx_powermail_pi1[__referrer][…]`, `[__trustedProperties]`,
  `[field][name|e_mail|antwort|datenschutzerklaerunggelesen|captcha|__hp]`,
  `[mail][form]=195`. Honeypot `__hp` must be sent empty; checkbox value
  `Ja`; captcha validated at the confirmation step.
- Confirmation POST (action=confirmation, cHash per page) → page
  "Sind diese Werte richtig?" with two forms; the "Weiter" form
  (`input[data-powermail-form-ajax="submit"]`) posts 12 hidden fields to
  action=create with its own cHash. Final POST → success text
  "Vielen Dank für die Teilnahme an unserem Adventskalender-Tages-Quiz!".
- Wrong captcha → re-rendered form with `ul.powermail_message_error`
  ("Falscher Captcha-Code eingegeben"). Retry needs a brand-new session.

**AI:** one `ai_task.generate_data` call per account+attempt with the captcha
image attached; structure `{antwort: text, captcha: number}`. Attachments
resolve through `media_source.async_get_media_image`, which our own
MediaSource serves straight from memory — no API key, no file, no public URL.

**Files:**

- `custom_components/trautz_salmen/parser.py` — pure bs4 parsing + request
  building (`door_url`, `parse_door_page`, `build_confirmation_data`,
  `parse_confirmation_page`, `is_success`). Tested against real page
  fixtures.
- `custom_components/trautz_salmen/solver.py` — aiohttp orchestration
  (`solve_for_account`), per-attempt fresh session, wrong-captcha retry
  (max 2 attempts), returns one result dict per account.
- `custom_components/trautz_salmen/ai.py` — `ai_task.generate_data` call,
  registers captcha bytes under a uuid in `hass.data`.
- `custom_components/trautz_salmen/media_source.py` — MediaSource serving
  the stored captcha bytes; empty browse folder to not break the Media panel.
- `custom_components/trautz_salmen/config_flow.py` — one entry per account:
  name, email (unique_id), ai_task entity selector. Options flow to edit.
- `custom_components/trautz_salmen/__init__.py` — entry lifecycle + domain
  service `solve` (fields: `day` optional 1–24, `submit` optional bool,
  default true) iterating all entries, response `{results: [...]}`.
- `tests/` — parser tests on real fixture pages; solver E2E test against an
  in-process aiohttp server replaying the real request/response chain.

**Automation (created at deploy time via ha-mcp):** time trigger 07:00 +
random delay template (no native random trigger exists) + `trautz_salmen.solve`
+ notify (pixel, iPhone, iPad).

**Non-goals:** sensors/entities for daily state, retrying more than once per
account per day, answer history storage.

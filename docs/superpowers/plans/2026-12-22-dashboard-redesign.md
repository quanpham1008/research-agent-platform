# Dashboard Redesign & Operating Guides Implementation Plan (research-agent-platform)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the research dashboard in the approved style B with left navigation, and add a per-screen "? Hướng dẫn" drawer. The drawer reads Markdown guides that agents can also fetch via `/api/guides` and the MCP tool `get_operating_guide`.

**Architecture:**
- A vendored ui-kit (`app/static/ui-kit/`: tokens.css, components.css, guide-drawer.js) is served by FastAPI `StaticFiles`.
- Guides are Markdown files with YAML front matter in `app/guides/`, loaded and validated by `app/guides.py`, and exposed by `app/api/guides.py` and one MCP tool.
- `dashboard.html` keeps all existing JS behavior and swaps its shell: top bar + left nav + per-screen header with the guide button.

**Tech Stack:** FastAPI/Starlette, vanilla HTML/CSS/JS, `markdown-it-py` (commonmark, `html=False`), PyYAML, pytest, Playwright (MCP) for screenshots, landing-page-platform `contrast-check.mjs` and the `design-reviewer` agent.

**Spec:** `docs/superpowers/specs/2026-12-22-dashboard-redesign-design.md` (this repo). Parallel plan for seo: `/home/quanpv/project/seo-growth-engine/docs/superpowers/plans/2026-12-22-dashboard-redesign.md`.

## Global Constraints

- Branch `feat/research-ui-redesign`, cut from `feat/railway-deploy`. Plans and specs are never committed.
- Style B tokens, exact names and values:
  - `--bg #f7f5f0`, `--surface #ffffff`, `--surface-subtle #f1eee6`, `--border #e2ddd2`;
  - `--ink #1f2a2b`, `--ink-muted #5f6a68`;
  - `--accent #1f6f5c`, `--accent-fg #ffffff`, `--accent-ink #1f6f5c`, `--accent-soft #e4efe9`;
  - `--ok #1f6f5c`/`--ok-soft #e4efe9`, `--warn #8a4f12`/`--warn-soft #f6ead9`, `--danger #a3352b`/`--danger-soft #f8e3e0`, `--info #2b5f8a`/`--info-soft #e2edf6`.
  - Every text/background pair is ≥ 4.5:1.
- Fonts: Be Vietnam Pro (UI), JetBrains Mono (numbers), with system fallbacks.
- Screen ids, exactly: `opportunities`, `report`, `alerts`, `scout`, `portfolio`, `weights`.
- Guide sections, exactly and in order: `Màn này để làm gì`, `Quy trình`, `Ý nghĩa số liệu`, `Chi phí & rủi ro`, `Dành cho agent`.
- Guide front matter: `id`, `title`, `summary` (≤ 140 chars), `order` (int). `id` equals the file stem.
- Agent lines have the form ``- `METHOD /path` — purpose``, and the path must be an existing FastAPI route template.
- No inline `onclick` with `${...}` interpolation. Keep `withBusy`, `Promise.allSettled`, the error banner, fetch timeout, note drafts and the stale-select guard.
- No business API changes. Every existing test keeps passing.
- Guide facts must match the code (see Task 3). No invented numbers.

## Review Focus

1. **Guide markdown containing raw HTML** (e.g. `<script>`). It must render escaped. Test: Task 2 `test_render_escapes_raw_html`.
2. **Unknown guide id** from the drawer or an agent. API returns 404 JSON and the MCP tool returns `valid_screens`, never a 500. Tests: Task 2 `test_get_unknown_guide_404`, Task 5 `test_mcp_unknown_screen_lists_valid`.
3. **Pressing `?` while typing a note**. It must not open the drawer. Covered by Task 4 Step 6 browser check.
4. **Deep link `/ui#weights` on reload.** It opens that screen; an unknown hash falls back to `opportunities`. Covered by Task 4 Step 6 browser check.
5. **ui-kit edited in seo instead of here**, so the two copies drift. The checksum test fails in seo. Test: Task 1 `test_design_md_checksums_match`.

---

## File Structure

```
app/static/ui-kit/tokens.css        # design tokens only
app/static/ui-kit/components.css    # shell + components, uses tokens only
app/static/ui-kit/guide-drawer.js   # GuideDrawer: open/close/attach, fetches /api/guides
app/guides.py                       # Guide model, parse/validate/load, render_html, agent_endpoints
app/api/guides.py                   # GET /api/guides, GET /api/guides/{guide_id}
app/guides/<id>.md                  # 6 guides
app/main.py                         # mount /static, include guides router
app/ui_templates/dashboard.html     # new shell, existing logic kept
mcp_server/server.py                # + get_operating_guide tool
DESIGN.md                           # palette, contrast results, ui-kit checksums
scripts/ui_kit_checksums.py         # prints/updates checksums block in DESIGN.md
tests/test_ui_kit.py
tests/test_guides.py
tests/test_dashboard_shell.py
```

---

### Task 1: ui-kit, static serving, DESIGN.md checksums

**Files:**
- Create: `app/static/ui-kit/tokens.css`, `app/static/ui-kit/components.css`, `app/static/ui-kit/guide-drawer.js`, `DESIGN.md`, `scripts/ui_kit_checksums.py`
- Modify: `app/main.py` (mount static)
- Test: `tests/test_ui_kit.py`

**Interfaces:**
- Produces:
  - URL `/static/ui-kit/{tokens.css,components.css,guide-drawer.js}`
  - JS global `GuideDrawer` with `attach({getCurrentScreen: () => string})`, `open(id: string)`, `close()`, `isOpen(): boolean`
  - CSS classes listed in Step 3
  - `DESIGN.md` checksum block, one line per file: ``- `<file>` sha256 `<64 hex>` ``

- [ ] **Step 1: Branch**

```bash
cd /home/quanpv/project/research-agent-platform && git checkout -b feat/research-ui-redesign
```

- [ ] **Step 2: Write the failing tests** (`tests/test_ui_kit.py`)

```python
"""ui-kit: served statically, accessible contrast, checksums recorded in DESIGN.md."""

import hashlib
import re
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "app" / "static" / "ui-kit"
FILES = ("tokens.css", "components.css", "guide-drawer.js")


def _vars(css: str) -> dict[str, str]:
    return {m.group(1): m.group(2).lower() for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", css)}


def _lum(hex_: str) -> float:
    rgb = [int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [
    ("--ink", "--bg"), ("--ink", "--surface"), ("--ink", "--surface-subtle"),
    ("--ink-muted", "--bg"), ("--ink-muted", "--surface"), ("--ink-muted", "--surface-subtle"),
    ("--accent-fg", "--accent"), ("--accent-ink", "--bg"), ("--accent-ink", "--surface"),
    ("--ok", "--ok-soft"), ("--warn", "--warn-soft"), ("--danger", "--danger-soft"), ("--info", "--info-soft"),
]


def test_kit_files_are_served():
    from app.main import app

    client = TestClient(app)
    for name in FILES:
        r = client.get(f"/static/ui-kit/{name}")
        assert r.status_code == 200, name
    assert "text/css" in client.get("/static/ui-kit/tokens.css").headers["content-type"]


def test_token_pairs_meet_wcag_aa():
    v = _vars((KIT / "tokens.css").read_text(encoding="utf-8"))
    failures = [f"{fg} on {bg}: {_ratio(v[fg], v[bg]):.2f}" for fg, bg in PAIRS if _ratio(v[fg], v[bg]) < 4.5]
    assert failures == []


def test_no_banned_purple_palette():
    css = (KIT / "tokens.css").read_text(encoding="utf-8").lower()
    for banned in ("#6366f1", "#8b5cf6", "#7c3aed", "#4f46e5", "indigo", "violet"):
        assert banned not in css


def test_design_md_checksums_match():
    recorded = dict(re.findall(r"- `([a-z.-]+)` sha256 `([0-9a-f]{64})`", (ROOT / "DESIGN.md").read_text(encoding="utf-8")))
    actual = {n: hashlib.sha256((KIT / n).read_bytes()).hexdigest() for n in FILES}
    assert recorded == actual, "ui-kit changed: run `python scripts/ui_kit_checksums.py --write` (research is the source of truth)"
```

- [ ] **Step 3: Run to see it fail**

Run: `.venv/bin/python -m pytest tests/test_ui_kit.py -q`
Expected: FAIL (`/static/ui-kit/tokens.css` 404, files missing).

- [ ] **Step 4: Create `app/static/ui-kit/tokens.css`**

```css
/* ui-kit tokens — style B "calm light". Source of truth: research-agent-platform. Do not edit copies. */
:root {
  --bg: #f7f5f0;
  --surface: #ffffff;
  --surface-subtle: #f1eee6;
  --border: #e2ddd2;
  --border-strong: #d8d2c4;
  --ink: #1f2a2b;
  --ink-muted: #5f6a68;
  --accent: #1f6f5c;
  --accent-fg: #ffffff;
  --accent-ink: #1f6f5c;
  --accent-soft: #e4efe9;
  --accent-hover: #185a4a;
  --ok: #1f6f5c;
  --ok-soft: #e4efe9;
  --warn: #8a4f12;
  --warn-soft: #f6ead9;
  --danger: #a3352b;
  --danger-soft: #f8e3e0;
  --info: #2b5f8a;
  --info-soft: #e2edf6;
  --font-ui: "Be Vietnam Pro", -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-num: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  --radius-sm: 7px;
  --radius: 10px;
  --radius-lg: 14px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --shadow-1: 0 1px 2px rgba(31, 42, 43, 0.06);
  --shadow-drawer: -12px 0 32px rgba(31, 42, 43, 0.12);
  --nav-width: 232px;
  --topbar-height: 56px;
  --drawer-width: 420px;
}
```

- [ ] **Step 5: Create `app/static/ui-kit/components.css`**

```css
/* ui-kit components — consume tokens.css only. Source of truth: research-agent-platform. */
* { box-sizing: border-box; }
html, body { margin: 0; }
body { font-family: var(--font-ui); background: var(--bg); color: var(--ink); line-height: 1.5; font-size: 14px; }
a { color: var(--accent-ink); }
.num { font-family: var(--font-num); font-variant-numeric: tabular-nums; }
.muted { color: var(--ink-muted); }

/* Shell */
.app { display: grid; grid-template-columns: var(--nav-width) minmax(0, 1fr); grid-template-rows: var(--topbar-height) 1fr; min-height: 100vh; }
.topbar { grid-column: 1 / -1; display: flex; align-items: center; gap: var(--space-3); padding: 0 var(--space-5); background: var(--surface); border-bottom: 1px solid var(--border); position: sticky; top: 0; z-index: 20; }
.topbar .brand { font-weight: 700; font-size: 16px; margin-right: auto; letter-spacing: -0.01em; }
.topbar .context-select { min-width: 220px; }
.sidenav { background: var(--surface-subtle); border-right: 1px solid var(--border); padding: var(--space-4) var(--space-3); display: flex; flex-direction: column; gap: 2px; }
.sidenav .nav-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-muted); padding: var(--space-3) var(--space-3) var(--space-1); font-weight: 600; }
.sidenav .nav-item { display: block; width: 100%; text-align: left; background: transparent; border: 0; border-radius: var(--radius-sm); padding: 8px 12px; color: var(--ink); font: inherit; cursor: pointer; }
.sidenav .nav-item:hover { background: var(--surface); }
.sidenav .nav-item[aria-current="page"] { background: var(--accent-soft); color: var(--accent-ink); font-weight: 600; }
.content { padding: var(--space-5) var(--space-6) var(--space-6); min-width: 0; max-width: 1280px; }
.screen[hidden] { display: none; }
.screen-head { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--space-4); margin-bottom: var(--space-4); }
.screen-head h1 { margin: 0; font-size: 22px; letter-spacing: -0.01em; }
.screen-head .screen-summary { margin: 4px 0 0; color: var(--ink-muted); max-width: 72ch; }

/* Buttons */
.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: var(--radius-sm); border: 1px solid var(--border-strong); background: var(--surface); color: var(--ink); font: inherit; font-weight: 500; cursor: pointer; }
.btn:hover { border-color: var(--ink-muted); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-fg); }
.btn.primary:hover { background: var(--accent-hover); }
.btn.sm { padding: 4px 10px; font-size: 13px; }
.btn:disabled { opacity: 0.55; cursor: not-allowed; }
.btn:focus-visible, .nav-item:focus-visible, .guide-btn:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.btn.selected-ok { background: var(--ok-soft); border-color: var(--ok); color: var(--ok); }
.btn.selected-warn { background: var(--warn-soft); border-color: var(--warn); color: var(--warn); }
.btn.selected-danger { background: var(--danger-soft); border-color: var(--danger); color: var(--danger); }
.guide-btn { flex: none; display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--border-strong); background: var(--surface); color: var(--accent-ink); border-radius: 999px; padding: 6px 14px; font: inherit; font-weight: 500; cursor: pointer; }
.guide-btn kbd { font-family: var(--font-num); font-size: 11px; border: 1px solid var(--border); border-radius: 4px; padding: 0 4px; color: var(--ink-muted); }

/* Forms */
input[type="text"], input[type="number"], textarea, select { font: inherit; color: var(--ink); background: var(--surface); border: 1px solid var(--border-strong); border-radius: var(--radius-sm); padding: 7px 10px; }
.form-row { display: flex; flex-direction: column; gap: 4px; margin-bottom: var(--space-3); }
.form-row label { font-size: 13px; color: var(--ink-muted); }

/* Cards, KPIs, pills */
.card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: var(--space-4) var(--space-4); margin-bottom: var(--space-3); box-shadow: var(--shadow-1); }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: var(--space-3); margin-bottom: var(--space-4); }
.kpi { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: var(--space-3) var(--space-4); }
.kpi .label { font-size: 13px; color: var(--ink-muted); }
.kpi .value { font-family: var(--font-num); font-size: 24px; font-weight: 600; margin-top: 2px; }
.kpi .sub { font-size: 12px; color: var(--ink-muted); }
.pill { display: inline-flex; align-items: center; padding: 1px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; background: var(--surface-subtle); color: var(--ink-muted); border: 1px solid var(--border); }
.pill.ok { background: var(--ok-soft); color: var(--ok); border-color: transparent; }
.pill.warn { background: var(--warn-soft); color: var(--warn); border-color: transparent; }
.pill.danger { background: var(--danger-soft); color: var(--danger); border-color: transparent; }
.pill.info { background: var(--info-soft); color: var(--info); border-color: transparent; }

/* Tables */
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }
th { color: var(--ink-muted); font-weight: 600; font-size: 12px; }
td code { white-space: nowrap; font-family: var(--font-num); font-size: 12px; }
pre.md { white-space: pre-wrap; font-family: var(--font-num); font-size: 12.5px; background: var(--surface-subtle); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: var(--space-4); max-height: 70vh; overflow: auto; }

/* Feedback */
.error-banner { display: none; margin-bottom: var(--space-4); padding: 10px 14px; border-radius: var(--radius-sm); background: var(--danger-soft); color: var(--danger); border: 1px solid var(--danger); }
.toast { position: fixed; right: 20px; bottom: 20px; background: var(--ink); color: var(--bg); padding: 10px 16px; border-radius: var(--radius-sm); display: none; z-index: 60; max-width: 420px; }
.modal-backdrop { position: fixed; inset: 0; background: rgba(31, 42, 43, 0.35); display: none; align-items: center; justify-content: center; padding: 20px; z-index: 40; }
.modal-backdrop.open { display: flex; }
.modal { background: var(--surface); border-radius: var(--radius-lg); max-width: 860px; width: 100%; max-height: 88vh; overflow: auto; padding: var(--space-5); }
.modal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: var(--space-4); }

/* Guide drawer */
.guide-scrim { position: fixed; inset: 0; background: rgba(31, 42, 43, 0.18); z-index: 49; }
.guide-drawer { position: fixed; top: 0; right: 0; bottom: 0; width: min(var(--drawer-width), 100vw); background: var(--surface); border-left: 1px solid var(--border); box-shadow: var(--shadow-drawer); z-index: 50; display: flex; flex-direction: column; transform: translateX(100%); transition: transform 0.2s ease; }
.guide-drawer.open { transform: translateX(0); }
.guide-drawer header { display: flex; justify-content: space-between; align-items: center; padding: var(--space-4) var(--space-5); border-bottom: 1px solid var(--border); }
.guide-drawer header h2 { margin: 0; font-size: 17px; }
.guide-drawer .guide-body { padding: var(--space-4) var(--space-5); overflow-y: auto; flex: 1; }
.guide-drawer .guide-body h2 { font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--accent-ink); margin: var(--space-5) 0 var(--space-2); }
.guide-drawer .guide-body h2:first-child { margin-top: 0; }
.guide-drawer .guide-body p, .guide-drawer .guide-body li { font-size: 14px; }
.guide-drawer .guide-body code { font-family: var(--font-num); font-size: 12px; background: var(--surface-subtle); padding: 1px 4px; border-radius: 4px; }
.guide-drawer footer { padding: var(--space-3) var(--space-5); border-top: 1px solid var(--border); }
@media (prefers-reduced-motion: reduce) { .guide-drawer { transition: none; } }

/* Responsive */
@media (max-width: 860px) {
  .app { grid-template-columns: 1fr; grid-template-rows: auto auto 1fr; }
  .topbar { flex-wrap: wrap; padding: var(--space-2) var(--space-4); height: auto; }
  .topbar .context-select { min-width: 0; flex: 1; }
  .sidenav { flex-direction: row; overflow-x: auto; padding: var(--space-2); border-right: 0; border-bottom: 1px solid var(--border); }
  .sidenav .nav-label { display: none; }
  .sidenav .nav-item { white-space: nowrap; width: auto; }
  .content { padding: var(--space-4); }
  .screen-head { flex-direction: column; }
}
```

- [ ] **Step 6: Create `app/static/ui-kit/guide-drawer.js`**

```js
/* GuideDrawer — right-side operating guide. Source of truth: research-agent-platform. Do not edit copies. */
(function () {
  const cache = new Map();
  let drawer, scrim, body, title, lastFocus, getCurrentScreen = () => null;

  function el(tag, attrs, text) {
    const e = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (text) e.textContent = text;
    return e;
  }

  function build() {
    scrim = el('div', { class: 'guide-scrim', hidden: '' });
    drawer = el('aside', { class: 'guide-drawer', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'guide-title', 'aria-hidden': 'true' });
    const header = el('header');
    title = el('h2', { id: 'guide-title' }, 'Hướng dẫn');
    const close = el('button', { class: 'btn sm', type: 'button', 'data-guide-close': '' }, 'Đóng (Esc)');
    header.append(title, close);
    body = el('div', { class: 'guide-body', tabindex: '-1' });
    const footer = el('footer');
    const all = el('button', { class: 'btn sm', type: 'button', 'data-guide-index': '' }, 'Tất cả hướng dẫn');
    footer.append(all);
    drawer.append(header, body, footer);
    document.body.append(scrim, drawer);
    scrim.addEventListener('click', close_);
    close.addEventListener('click', close_);
    all.addEventListener('click', showIndex);
    drawer.addEventListener('keydown', trapFocus);
  }

  async function fetchJson(url) {
    if (cache.has(url)) return cache.get(url);
    const res = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`${res.status}`);
    const data = await res.json();
    cache.set(url, data);
    return data;
  }

  function showError(msg) {
    body.replaceChildren(el('p', { class: 'muted' }, `Không tải được hướng dẫn (${msg}). Thử lại sau.`));
  }

  async function open(id) {
    if (!drawer) build();
    lastFocus = document.activeElement;
    scrim.hidden = false;
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    title.textContent = 'Hướng dẫn';
    body.replaceChildren(el('p', { class: 'muted' }, 'Đang tải…'));
    body.focus();
    try {
      const g = await fetchJson(`/api/guides/${encodeURIComponent(id)}`);
      title.textContent = g.title;
      body.innerHTML = g.html; // server-rendered with markdown-it html=False: raw HTML in guides is escaped
    } catch (e) {
      showError(e.message);
    }
  }

  async function showIndex() {
    try {
      const list = await fetchJson('/api/guides');
      title.textContent = 'Tất cả hướng dẫn';
      const ul = el('ul');
      list.forEach((g) => {
        const li = el('li');
        const b = el('button', { class: 'btn sm', type: 'button' }, g.title);
        b.addEventListener('click', () => open(g.id));
        li.append(b, el('p', { class: 'muted' }, g.summary));
        ul.append(li);
      });
      body.replaceChildren(ul);
    } catch (e) {
      showError(e.message);
    }
  }

  function close_() {
    if (!drawer || !drawer.classList.contains('open')) return;
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
    scrim.hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function trapFocus(e) {
    if (e.key !== 'Tab') return;
    const f = drawer.querySelectorAll('button, [href], [tabindex]:not([tabindex="-1"])');
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  function isTyping(t) {
    return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
  }

  function attach(opts) {
    getCurrentScreen = (opts && opts.getCurrentScreen) || getCurrentScreen;
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && drawer && drawer.classList.contains('open')) { e.stopPropagation(); close_(); return; }
      if (e.key === '?' && !isTyping(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const id = getCurrentScreen();
        if (id) { e.preventDefault(); open(id); }
      }
    }, true);
    document.addEventListener('click', (e) => {
      const b = e.target.closest('[data-action="open-guide"]');
      if (b) open(b.dataset.guide || getCurrentScreen());
    });
  }

  window.GuideDrawer = { attach, open, close: close_, isOpen: () => !!(drawer && drawer.classList.contains('open')) };
})();
```

- [ ] **Step 7: Mount static in `app/main.py`**

Add imports and the mount after `app = FastAPI(...)` and the middleware:

```python
from pathlib import Path

from fastapi.staticfiles import StaticFiles

app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
```

- [ ] **Step 8: Create `scripts/ui_kit_checksums.py`**

```python
"""Print or rewrite the ui-kit checksum block in DESIGN.md (research-agent-platform is the source of truth)."""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "app" / "static" / "ui-kit"
FILES = ("tokens.css", "components.css", "guide-drawer.js")
START, END = "<!-- ui-kit-checksums:start -->", "<!-- ui-kit-checksums:end -->"


def block() -> str:
    lines = [f"- `{n}` sha256 `{hashlib.sha256((KIT / n).read_bytes()).hexdigest()}`" for n in FILES]
    return "\n".join([START, *lines, END])


if __name__ == "__main__":
    if "--write" in sys.argv:
        design = ROOT / "DESIGN.md"
        text = design.read_text(encoding="utf-8")
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), block(), text, flags=re.S)
        design.write_text(text, encoding="utf-8")
    print(block())
```

- [ ] **Step 9: Create `DESIGN.md`**

```markdown
# DESIGN — Research Desk / SEO Desk (style B, "calm light")

Source of truth for the ui-kit is `research-agent-platform/app/static/ui-kit/`. seo-growth-engine receives an exact copy via `scripts/sync-ui-kit.sh`; never edit the copy.

## Palette and measured contrast (WCAG AA ≥ 4.5:1)

| Token | Hex | Pair | Ratio |
|---|---|---|---|
| `--ink` | #1f2a2b | on `--bg` #f7f5f0 / `--surface` #ffffff | 13.53 / 14.74 |
| `--ink-muted` | #5f6a68 | on bg / surface / surface-subtle #f1eee6 | 5.14 / 5.60 / 4.83 |
| `--accent` | #1f6f5c | as text on bg | 5.53 |
| `--accent-fg` | #ffffff | on accent | 6.02 |
| `--ok` | #1f6f5c | on `--ok-soft` #e4efe9 | 5.11 |
| `--warn` | #8a4f12 | on `--warn-soft` #f6ead9 | 5.51 |
| `--danger` | #a3352b | on `--danger-soft` #f8e3e0 | 5.50 |
| `--info` | #2b5f8a | on `--info-soft` #e2edf6 | 5.69 |

Not allowed: #6b7472 (4.41 on bg), indigo/violet palettes, purple-blue gradients.

## Type
- UI: Be Vietnam Pro 400/500/600/700 (Vietnamese-complete). Numbers: JetBrains Mono, `tabular-nums`.
- Screen title 22px/700; body 14px; labels 12–13px muted.

## Status semantics
- BUILD / done / approve / scale / go → `ok`.
- REVIEW / watch / validating / running → `warn`.
- SKIP / reject / kill / failed / exhausted → `danger`.
- Info / mode tags → `info`.

## Anti-slop rules applied (from landing-page-platform Tier 0–2)
- No emoji icons.
- No generic button copy (Submit / Click here / Learn more); buttons name the action ("Chạy Analyze", "Lưu Postmortem").
- No placeholder imagery.
- No invented numbers in guides.

## ui-kit checksums
<!-- ui-kit-checksums:start -->
<!-- ui-kit-checksums:end -->
```

Then run: `.venv/bin/python scripts/ui_kit_checksums.py --write`

- [ ] **Step 10: Run tests**

Run: `.venv/bin/python -m pytest tests/test_ui_kit.py -q && .venv/bin/python -m pytest -q`
Expected: 4 passed; full suite green.

- [ ] **Step 11: Cross-check contrast with landing-page-platform**

Run: `node /home/quanpv/project/landing-page-platform/scripts/harness/contrast-check.mjs app/static/ui-kit/tokens.css`
Expected: all required pairs pass, exit 0.

- [ ] **Step 12: Commit**

```bash
git add app/static/ui-kit app/main.py scripts/ui_kit_checksums.py DESIGN.md tests/test_ui_kit.py
git commit -m "feat(ui-kit): style B tokens, components and guide drawer served at /static"
```

---

### Task 2: Guides module and API

**Files:**
- Create: `app/guides.py`, `app/api/guides.py`
- Modify: `app/main.py` (include router), `pyproject.toml` + `requirements.txt` (`markdown-it-py>=3.0.0`, `pyyaml>=6.0`)
- Test: `tests/test_guides.py`

**Interfaces:**
- Consumes: nothing from Task 1.
- Produces:
  - `app.guides.Guide` (frozen dataclass: `id: str, title: str, summary: str, order: int, markdown: str`; property `html: str`; methods `summary_dict() -> dict`, `detail_dict() -> dict`)
  - `app.guides.GuideError(ValueError)`
  - `app.guides.parse_guide(text: str, source: str) -> Guide`
  - `app.guides.load_guides(directory: Path = GUIDES_DIR) -> dict[str, Guide]`
  - `app.guides.get_guides() -> dict[str, Guide]` (cached)
  - `app.guides.render_html(markdown: str) -> str`
  - `app.guides.agent_endpoints(markdown: str) -> list[tuple[str, str]]`
  - `REQUIRED_SECTIONS`
  - Routes: `GET /api/guides` → `list[{id,title,summary,order}]`; `GET /api/guides/{guide_id}` → `{id,title,summary,order,markdown,html}` or 404

- [ ] **Step 1: Install deps**

Add `"markdown-it-py>=3.0.0",` and `"pyyaml>=6.0",` to `[project] dependencies` in `pyproject.toml`, and the same lines to `requirements.txt`.

Run: `.venv/bin/pip install "markdown-it-py>=3.0.0" "pyyaml>=6.0"`

- [ ] **Step 2: Write the failing tests** (`tests/test_guides.py`)

```python
"""Operating guides: strict format, safe rendering, API, and agent endpoints that really exist."""

import re
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.guides import REQUIRED_SECTIONS, GuideError, agent_endpoints, load_guides, parse_guide, render_html

ROOT = Path(__file__).resolve().parent.parent

BODY = "\n\n".join(f"## {s}\n\nnội dung" for s in REQUIRED_SECTIONS[:-1]) + "\n\n## Dành cho agent\n\n- `GET /api/watches` — liệt kê watch\n"


def doc(front: str = "id: demo\ntitle: Demo\nsummary: Một câu.\norder: 1", body: str = BODY) -> str:
    return f"---\n{front}\n---\n{body}"


def test_parse_valid_guide():
    g = parse_guide(doc(), "demo.md")
    assert (g.id, g.title, g.summary, g.order) == ("demo", "Demo", "Một câu.", 1)
    assert "<h2>Quy trình</h2>" in g.html


@pytest.mark.parametrize(
    "text",
    [
        "## no front matter",
        doc(front="id: demo\ntitle: Demo\norder: 1"),
        doc(front="id: demo\ntitle: Demo\nsummary: " + "x" * 141 + "\norder: 1"),
        doc(body=BODY.replace("## Quy trình", "## Steps")),
        doc(body=BODY.replace("- `GET /api/watches` — liệt kê watch", "không có endpoint")),
    ],
    ids=["no-front-matter", "missing-summary", "summary-too-long", "wrong-section", "no-agent-endpoint"],
)
def test_rejects_malformed_guides(text):
    with pytest.raises(GuideError):
        parse_guide(text, "demo.md")


def test_id_must_match_file_name(tmp_path):
    (tmp_path / "other.md").write_text(doc(), encoding="utf-8")
    with pytest.raises(GuideError, match="other.md"):
        load_guides(tmp_path)


def test_render_escapes_raw_html():
    html = render_html("<script>alert(1)</script>\n\n**ok**")
    assert "<script>" not in html and "&lt;script&gt;" in html and "<strong>ok</strong>" in html


def test_agent_endpoints_parsing():
    md = "## Dành cho agent\n\n- `GET /api/watches` — a\n- `POST /api/watches/{slug}/deep-dive` — b\n"
    assert agent_endpoints(md) == [("GET", "/api/watches"), ("POST", "/api/watches/{slug}/deep-dive")]


def _client():
    from app.main import app

    return TestClient(app)


def test_list_guides_sorted_by_order():
    data = _client().get("/api/guides").json()
    assert [g["order"] for g in data] == sorted(g["order"] for g in data)
    assert {"id", "title", "summary", "order"} <= set(data[0])


def test_get_guide_detail():
    first = _client().get("/api/guides").json()[0]["id"]
    g = _client().get(f"/api/guides/{first}").json()
    assert g["id"] == first and g["markdown"] and g["html"].startswith("<")


def test_get_unknown_guide_404():
    r = _client().get("/api/guides/does-not-exist")
    assert r.status_code == 404
    assert "detail" in r.json()


def _norm(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_agent_endpoints_exist_in_app():
    from app.main import app

    routes = {(m, _norm(r.path)) for r in app.routes if isinstance(r, APIRoute) for m in r.methods}
    missing = [
        f"{gid}: {m} {p}" for gid, g in load_guides().items() for m, p in agent_endpoints(g.markdown) if (m, _norm(p)) not in routes
    ]
    assert missing == []
```

- [ ] **Step 3: Run to see it fail**

Run: `.venv/bin/python -m pytest tests/test_guides.py -q`
Expected: collection error `No module named 'app.guides'`.

- [ ] **Step 4: Implement `app/guides.py`**

```python
"""Operating guides: one Markdown file per dashboard screen, read by humans (drawer) and agents (API/MCP)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt

GUIDES_DIR = Path(__file__).resolve().parent / "guides"
REQUIRED_FIELDS = ("id", "title", "summary", "order")
REQUIRED_SECTIONS = ("Màn này để làm gì", "Quy trình", "Ý nghĩa số liệu", "Chi phí & rủi ro", "Dành cho agent")
MAX_SUMMARY = 140

_FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)
_HEADING = re.compile(r"^## (.+?)\s*$", re.M)
_AGENT_LINE = re.compile(r"^- `(GET|POST|PUT|PATCH|DELETE) (/[^`\s]*)`", re.M)
# html=False: any raw HTML in a guide is escaped, so guides can never inject markup into the dashboard.
_MD = MarkdownIt("commonmark", {"html": False})


class GuideError(ValueError):
    pass


@dataclass(frozen=True)
class Guide:
    id: str
    title: str
    summary: str
    order: int
    markdown: str

    @property
    def html(self) -> str:
        return render_html(self.markdown)

    def summary_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "summary": self.summary, "order": self.order}

    def detail_dict(self) -> dict[str, Any]:
        return {**self.summary_dict(), "markdown": self.markdown, "html": self.html}


def render_html(markdown: str) -> str:
    return _MD.render(markdown)


def agent_endpoints(markdown: str) -> list[tuple[str, str]]:
    _, _, section = markdown.partition("## Dành cho agent")
    return _AGENT_LINE.findall(section)


def parse_guide(text: str, source: str) -> Guide:
    m = _FRONT.match(text.replace("\r\n", "\n"))
    if not m:
        raise GuideError(f"{source}: missing YAML front matter (--- ... ---)")
    meta = yaml.safe_load(m.group(1)) or {}
    missing = [f for f in REQUIRED_FIELDS if f not in meta]
    if missing:
        raise GuideError(f"{source}: missing front matter fields {missing}")
    summary = str(meta["summary"]).strip()
    if len(summary) > MAX_SUMMARY:
        raise GuideError(f"{source}: summary is {len(summary)} chars (max {MAX_SUMMARY})")
    body = m.group(2).strip() + "\n"
    headings = tuple(_HEADING.findall(body))
    if headings != REQUIRED_SECTIONS:
        raise GuideError(f"{source}: sections must be exactly {list(REQUIRED_SECTIONS)}, got {list(headings)}")
    if not agent_endpoints(body):
        raise GuideError(f"{source}: 'Dành cho agent' needs at least one line like - `GET /api/...` — purpose")
    return Guide(id=str(meta["id"]), title=str(meta["title"]), summary=summary, order=int(meta["order"]), markdown=body)


def load_guides(directory: Path = GUIDES_DIR) -> dict[str, Guide]:
    guides: dict[str, Guide] = {}
    for path in sorted(directory.glob("*.md")):
        guide = parse_guide(path.read_text(encoding="utf-8"), path.name)
        if guide.id != path.stem:
            raise GuideError(f"{path.name}: front matter id {guide.id!r} must equal file name {path.stem!r}")
        guides[guide.id] = guide
    return guides


@lru_cache
def get_guides() -> dict[str, Guide]:
    return load_guides()
```

- [ ] **Step 5: Implement `app/api/guides.py` and include it**

```python
"""Operating guides API: the same content the dashboard drawer shows, for humans and agents."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.guides import get_guides

router = APIRouter(prefix="/api/guides", tags=["guides"])


@router.get("")
async def list_guides() -> list[dict[str, Any]]:
    return [g.summary_dict() for g in sorted(get_guides().values(), key=lambda g: g.order)]


@router.get("/{guide_id}")
async def get_guide(guide_id: str) -> dict[str, Any]:
    guide = get_guides().get(guide_id)
    if guide is None:
        raise HTTPException(status_code=404, detail=f"Unknown guide {guide_id!r}. Valid: {sorted(get_guides())}")
    return guide.detail_dict()
```

In `app/main.py`: `from app.api.guides import router as guides_router` and `app.include_router(guides_router)` next to the other routers.

- [ ] **Step 6: Add one temporary guide so API tests have data**

Create `app/guides/opportunities.md` with the full content from Task 3 Step 2. Task 3 adds the other five.

- [ ] **Step 7: Run tests**

Run: `.venv/bin/python -m pytest tests/test_guides.py -q && .venv/bin/python -m pytest -q`
Expected: all pass (11 in this file); full suite green.

- [ ] **Step 8: Commit**

```bash
git add app/guides.py app/api/guides.py app/main.py app/guides/opportunities.md pyproject.toml requirements.txt tests/test_guides.py
git commit -m "feat(guides): validated Markdown operating guides served at /api/guides"
```

---

### Task 3: Write the six guides from the code

**Files:**
- Create: `app/guides/report.md`, `alerts.md`, `scout.md`, `portfolio.md`, `weights.md`
- Keep: `app/guides/opportunities.md` (from Task 2)
- Test: existing `tests/test_guides.py::test_agent_endpoints_exist_in_app` and `load_guides` (all six must parse)

**Interfaces:**
- Consumes: `parse_guide` format (Task 2).
- Produces: guide ids `opportunities, report, alerts, scout, portfolio, weights`, with `order` 1–6 in that sequence.

Facts below were read from the code on 2026-12-22. Before writing, re-check each one against the cited file; if the code differs, the code wins.

- [ ] **Step 1: Add a coverage test (fails until all six exist)** to `tests/test_guides.py`:

```python
def test_all_research_screens_have_guides():
    assert set(load_guides()) == {"opportunities", "report", "alerts", "scout", "portfolio", "weights"}
```

Run: `.venv/bin/python -m pytest tests/test_guides.py::test_all_research_screens_have_guides -q`
Expected: FAIL (only `opportunities`).

- [ ] **Step 2: `app/guides/opportunities.md`**

```markdown
---
id: opportunities
title: Cơ hội & Review
summary: Duyệt từng cụm nỗi đau người dùng của watch đang chọn; nhãn của bạn dùng để hiệu chỉnh trọng số chấm điểm.
order: 1
---
## Màn này để làm gì

Mỗi thẻ là một cụm nỗi đau (pain cluster) gom từ review, bình luận và bài viết của watch đang chọn. Bạn đọc điểm, xu hướng và bằng chứng, rồi gắn nhãn Approve / Watch / Reject để hệ thống học khẩu vị của bạn.

## Quy trình

1. Chọn watch ở ô trên cùng.
2. Nếu chưa có thẻ nào: bấm **Chạy Collect**, chờ xong rồi bấm **Chạy Analyze**.
3. Đọc từ trên xuống (đã xếp theo điểm): điểm, nhãn BUILD/REVIEW/SKIP, xu hướng, số tác giả, nền tảng.
4. Ghi chú lý do vào ô ghi chú, rồi bấm **Approve**, **Watch** hoặc **Reject**.
5. Cơ hội đáng làm: bấm **Deep-Dive** để có bản phân tích kèm trích dẫn đã kiểm.
6. Gắn đủ nhãn rồi sang màn **Trọng số chấm điểm** để hiệu chỉnh.

## Ý nghĩa số liệu

- **Điểm 0–100**: tổng hợp có trọng số của ODI, WTP (sẵn sàng trả tiền), tần suất, xu hướng, khả thi. Trọng số hiện hành xem ở màn Trọng số.
- **BUILD**: điểm ≥ 62 và độ tin cậy HIGH hoặc MEDIUM. **REVIEW**: điểm ≥ 45. **SKIP**: còn lại (`analysis/scoring.py`).
- **rising / steady / declining / emerging / persistent**: trạng thái xu hướng qua các tuần; `growth` là % thay đổi; `Nw` là số tuần cụm còn xuất hiện.
- **tác giả / mentions**: số người khác nhau đã nói về nỗi đau / tổng số lần nhắc.

## Chi phí & rủi ro

- **Deep-Dive** gọi LLM qua AI gateway (dùng quota key miễn phí) và có thể tốn vài chục giây; nút bị khoá trong lúc chạy.
- **Chạy Collect** có thể gọi các API thu thập trả phí đã cấu hình (Apify, Firecrawl, BrightData, …) trong giới hạn mỗi lần chạy.
- **Chạy Analyze** có bước trích xuất bằng LLM khi `LLM_EXTRACT_ENABLED` bật (tối đa `MAX_LLM_CALLS_PER_RUN`, mặc định 40).
- Gắn nhãn chỉ ghi vào cơ sở dữ liệu, không tốn phí.

## Dành cho agent

- `GET /api/watches` — liệt kê watch
- `GET /api/watches/{slug}/opportunities` — cụm cơ hội đã xếp hạng của một watch
- `GET /api/reviews` — các nhãn HITL đã gắn
- `POST /api/reviews` — gắn nhãn `{watch_slug, cluster_slug, label: approve|watch|reject, note}`
- `POST /api/watches/{slug}/deep-dive` — chạy deep-dive `{cluster_slug, use_llm, run_trends}` (tốn LLM)
- `POST /api/jobs/collect` — lên lịch thu thập (`?watch=slug`)
- `POST /api/jobs/analyze` — lên lịch phân tích (`?watch=slug`)
```

- [ ] **Step 3: `app/guides/report.md`**

```markdown
---
id: report
title: Báo cáo Discovery
summary: Báo cáo tổng hợp gần nhất của watch: độ phủ dữ liệu, phân khúc người dùng, nỗi đau và cơ hội.
order: 2
---
## Màn này để làm gì

Đọc báo cáo Markdown mà bước Analyze tạo cho watch đang chọn: nguồn dữ liệu đã thu, phân khúc người dùng, nỗi đau chính và danh sách cơ hội.

## Quy trình

1. Chọn watch ở ô trên cùng.
2. Đọc dòng đầu: thời điểm tạo, chế độ trích xuất, số item / pain / cơ hội.
3. Nếu báo cáo cũ hoặc chưa có: bấm **Chạy Analyze** rồi mở lại màn này.

## Ý nghĩa số liệu

- **Chế độ trích xuất**: `heuristic_lexicon` là trích xuất tất định theo từ điển; chế độ có LLM chỉ xuất hiện khi bước trích xuất LLM chạy thành công.
- **Items**: tổng bản ghi trong kho của watch. **Pains**: tín hiệu nỗi đau sau lọc. **Opps**: số cụm cơ hội.

## Chi phí & rủi ro

- Chỉ đọc, không tốn phí. Tạo lại báo cáo cần **Chạy Analyze** (xem màn Cơ hội & Review).

## Dành cho agent

- `GET /api/watches/{slug}/report` — báo cáo Markdown mới nhất của watch
- `POST /api/jobs/analyze` — tạo lại báo cáo (`?watch=slug`)
```

- [ ] **Step 4: `app/guides/alerts.md`**

```markdown
---
id: alerts
title: Cảnh báo & Quota
summary: Cảnh báo cơ hội BUILD, cụm đang tăng, và mức dùng quota của từng connector trong kỳ hiện tại.
order: 3
---
## Màn này để làm gì

Gom các tín hiệu cần chú ý: cơ hội BUILD mới, cụm nỗi đau tăng mạnh, connector sắp hoặc đã hết quota.

## Quy trình

1. Đọc cảnh báo chưa xác nhận ở đầu danh sách.
2. Mở watch tương ứng ở màn Cơ hội & Review để xem chi tiết.
3. Bấm **Ack** để đánh dấu đã xem.
4. Xem bảng quota: connector nào **EXHAUSTED** sẽ bị bỏ qua tới kỳ sau.

## Ý nghĩa số liệu

- Cảnh báo **opportunity_build** chỉ tạo khi cụm là BUILD và điểm ≥ `ALERT_MIN_SCORE` (mặc định 70).
- Cảnh báo quota bật khi dùng ≥ `ALERT_QUOTA_WARN_PCT` (mặc định 90%) quota kỳ.
- **Units Used / Calls**: đơn vị quota và số lời gọi connector trong kỳ.

## Chi phí & rủi ro

- Ack chỉ đổi trạng thái cảnh báo, không tốn phí và không xoá dữ liệu.

## Dành cho agent

- `GET /api/alerts` — danh sách cảnh báo (`?unacknowledged_only=true`, `?limit=`)
- `POST /api/alerts/{alert_id}/ack` — xác nhận đã xem
- `GET /api/quota` — mức dùng quota theo connector
```

- [ ] **Step 5: `app/guides/scout.md`**

```markdown
---
id: scout
title: Niche Scout & Jobs
summary: Quét nhanh độ bất mãn trên App Store kết hợp Google Trends để tìm ngách mới, và xem lịch sử các job đã chạy.
order: 4
---
## Màn này để làm gì

Tìm ngách mới trước khi tạo watch, và theo dõi các job Collect/Analyze/Cleanup đã chạy (thành công hay lỗi).

## Quy trình

1. Bấm **Chạy Blue-Ocean Micro-Niche Scout** (ngách nhỏ, ít cạnh tranh) hoặc **Chạy Broad Top-5 Scout**.
2. Chờ khoảng 10–20 giây; bảng xếp hạng ngách hiện ra với điểm, số app và % bất mãn.
3. Ngách đáng theo dõi: tạo watch mới bằng nút **+ Watch** trên thanh đầu.
4. Xem bảng **Lịch sử Job Runs** để kiểm tra job lỗi và thông báo lỗi.

## Ý nghĩa số liệu

- **Dissat %**: tỉ lệ review không hài lòng trong các app tìm được của ngách.
- **Apps**: số app khớp ngách. **Score**: điểm xếp hạng ngách của scout.
- **Status** job: `done`, `failed`, hoặc đang chạy.

## Chi phí & rủi ro

- Scout gọi App Store và Google Trends; không dùng LLM. Bị khoá trong lúc chạy để tránh gọi trùng.

## Dành cho agent

- `POST /api/jobs/scout` — chạy scout (`?mode=blue-ocean|broad`)
- `GET /api/jobs` — lịch sử job (`?limit=`)
- `POST /api/watches` — tạo watch mới
```

- [ ] **Step 6: `app/guides/portfolio.md`**

```markdown
---
id: portfolio
title: Portfolio FinOps
summary: Thí nghiệm kiểm chứng 14 ngày, sức khoẻ tài chính của từng app và postmortem Scale/Kill/Pivot.
order: 5
---
## Màn này để làm gì

Theo dõi các app đã dựng từ cơ hội: thí nghiệm 14 ngày có đạt chuẩn không, app nào nên Scale, Re-architect hay Kill, và ghi lại bài học.

## Quy trình

1. **+ New Experiment**: nhập ID, app, segment (B2C/B2B), market và số liệu (visitors, CTA clicks, intent, paid orders).
2. Bấm **Evaluate** trên dòng thí nghiệm để nhận quyết định.
3. **Evaluate FinOps** để chấm sức khoẻ tài chính các app (cần PostHog/Supabase; chưa cấu hình thì ở chế độ thủ công).
4. Khi chốt số phận app: **Postmortem**, chọn scale / kill / pivot, ghi lý do và bài học.

## Ý nghĩa số liệu

- Thí nghiệm (`analysis/validation_gate.py`):
  - Dưới 500 visitors → **validating**.
  - CTR ≥ 10% nhưng intent < 1% → **kill** ngay (tò mò suông).
  - Đạt chuẩn → **go**:
    - B2C: CTR ≥ 15%, intent ≥ 6%, presell ≥ 1% hoặc ≥ 5 đơn trả tiền.
    - B2B: CTR ≥ 8%, intent ≥ 3%, presell ≥ 1.5% hoặc ≥ 3 đơn trả tiền.
  - Hết cửa sổ (mặc định 14 ngày) mà chưa đạt → **kill**.
- FinOps (`governance/finops_evaluator.py`):
  - **KILL**: thí nghiệm kill, hoặc ≥ 30 ngày mà 0 đơn, hoặc override > 35%.
  - **RE-ARCHITECT**: ≥ 30 lần dùng tool, kèm biên lãi < 60%, hoặc override > 25%, hoặc lỗ mà chi phí AI > $5.
  - **SCALE**: ≥ 10 đơn, biên lãi ≥ 65%, override < 20%.
  - Còn lại **VALIDATING**.
- Postmortem scale/kill có trọng số gấp 2 khi hiệu chỉnh trọng số; pivot chỉ để học.

## Chi phí & rủi ro

- Evaluate FinOps gọi PostHog/Supabase (chỉ đọc). Các thao tác khác chỉ ghi cơ sở dữ liệu.
- Quyết định go/kill tạo cảnh báo ở màn Cảnh báo.

## Dành cho agent

- `GET /api/governance/experiments` — danh sách thí nghiệm
- `POST /api/governance/experiments` — tạo/cập nhật thí nghiệm
- `POST /api/governance/experiments/{experiment_id}/evaluate` — chấm thí nghiệm
- `GET /api/governance/finops` — snapshot FinOps mới nhất
- `POST /api/governance/finops/evaluate` — chấm FinOps
- `GET /api/governance/postmortems` — danh sách postmortem
- `POST /api/governance/postmortems` — ghi postmortem
```

- [ ] **Step 7: `app/guides/weights.md`**

```markdown
---
id: weights
title: Trọng số chấm điểm
summary: Trọng số đang dùng để chấm cơ hội, và hiệu chỉnh lại chúng từ các nhãn Approve/Reject của bạn.
order: 6
---
## Màn này để làm gì

Xem 5 trọng số đang dùng và hiệu chỉnh chúng theo nhãn bạn đã gắn, để điểm phản ánh đúng khẩu vị của bạn hơn.

## Quy trình

1. Gắn nhãn Approve/Reject cho các cơ hội ở màn Cơ hội & Review (cần cả hai loại).
2. Bấm **Calibrate Weights**.
3. Xem phương pháp và số mẫu; nếu vẫn là `default_prior` thì cần thêm nhãn.
4. Bảo trì: **Dọn raw text > 180 ngày** để xoá văn bản gốc cũ (giữ số liệu tổng hợp).

## Ý nghĩa số liệu

- Mặc định (`analysis/calibration.py`): ODI 35%, WTP 20%, tần suất 15%, xu hướng 10%, khả thi 20%.
- **default_prior**: chưa đủ dữ liệu; cần ≥ 6 mẫu quyết định, có cả Approve lẫn Reject.
- **logistic_regression**: đã hiệu chỉnh từ nhãn; mỗi trọng số tối thiểu 5%.
- Số **mẫu** đếm nhãn Approve/Reject (Watch không tính).

## Chi phí & rủi ro

- Calibrate chạy cục bộ, không tốn phí; trọng số mới áp dụng cho lần Analyze sau.
- Dọn raw text **xoá vĩnh viễn** văn bản gốc quá `RAW_TEXT_RETENTION_DAYS` (mặc định 180 ngày).

## Dành cho agent

- `GET /api/reviews/calibration` — trọng số hiện hành
- `POST /api/reviews/calibrate` — hiệu chỉnh lại
- `POST /api/jobs/cleanup` — dọn raw text cũ
```

- [ ] **Step 8: Run tests**

Run: `.venv/bin/python -m pytest tests/test_guides.py -q && .venv/bin/python -m pytest -q`
Expected: all pass, including `test_all_research_screens_have_guides` and `test_agent_endpoints_exist_in_app`. If an endpoint is missing, fix the guide line to the real route; never add a route.

- [ ] **Step 9: Commit**

```bash
git add app/guides tests/test_guides.py
git commit -m "docs(guides): operating guides for all six research screens, facts from code"
```

---

### Task 4: New dashboard shell

**Files:**
- Modify: `app/ui_templates/dashboard.html`
- Test: `tests/test_dashboard_shell.py`

**Interfaces:**
- Consumes:
  - CSS classes and `GuideDrawer` (Task 1)
  - `/api/guides` (Task 2)
  - guide ids (Task 3)
- Produces:
  - DOM contract: `nav button.nav-item[data-screen=<id>]` for the 6 ids; `section.screen#screen-<id>`; inside each, `.screen-head h1`, `p.screen-summary[data-guide-summary=<id>]`, `button.guide-btn[data-action="open-guide"][data-guide=<id>]`
  - `select#watch-select`
  - JS `showScreen(id)` replaces `switchTab`

- [ ] **Step 1: Write the failing tests** (`tests/test_dashboard_shell.py`)

```python
"""Dashboard shell contract: ui-kit loaded, one screen + guide button per guide, no unsafe inline handlers."""

import re
from pathlib import Path

from app.guides import load_guides

HTML = (Path(__file__).resolve().parent.parent / "app" / "ui_templates" / "dashboard.html").read_text(encoding="utf-8")


def test_loads_ui_kit():
    for asset in ("/static/ui-kit/tokens.css", "/static/ui-kit/components.css", "/static/ui-kit/guide-drawer.js"):
        assert asset in HTML


def test_every_screen_has_nav_section_and_guide_button():
    ids = set(load_guides())
    assert set(re.findall(r'data-screen="([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'id="screen-([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'data-action="open-guide" data-guide="([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'data-guide-summary="([a-z-]+)"', HTML)) == ids


def test_single_watch_selector_and_no_legacy_sidebar():
    assert HTML.count('id="watch-select"') == 1
    assert 'id="watch-list"' not in HTML


def test_no_inline_handlers_with_interpolation():
    assert not re.search(r'onclick="[^"]*\$\{', HTML)
```

Run: `.venv/bin/python -m pytest tests/test_dashboard_shell.py -q`
Expected: FAIL (assets and new DOM absent).

- [ ] **Step 2: Replace `<head>` styles and shell markup**

Remove the inline `<style>` block except the small page-specific rules listed in Step 4, and add to `<head>`:

```html
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="/static/ui-kit/tokens.css" />
<link rel="stylesheet" href="/static/ui-kit/components.css" />
<script src="/static/ui-kit/guide-drawer.js" defer></script>
```

Replace `<header>` + `.layout` with:

```html
<div class="app">
  <header class="topbar">
    <span class="brand">Research Desk</span>
    <label class="muted" for="watch-select">Watch</label>
    <select id="watch-select" class="context-select" data-action-change="select-watch"></select>
    <button class="btn" type="button" data-action="new-watch">+ Watch</button>
    <button class="btn" type="button" data-action="job" data-kind="collect">Chạy Collect</button>
    <button class="btn primary" type="button" data-action="job" data-kind="analyze">Chạy Analyze</button>
    <button class="btn" type="button" data-action="refresh">Làm mới</button>
  </header>
  <nav class="sidenav" aria-label="Màn hình">
    <div class="nav-label">Màn hình</div>
    <button class="nav-item" type="button" data-screen="opportunities">Cơ hội &amp; Review</button>
    <button class="nav-item" type="button" data-screen="report">Báo cáo Discovery</button>
    <button class="nav-item" type="button" data-screen="alerts">Cảnh báo &amp; Quota</button>
    <button class="nav-item" type="button" data-screen="scout">Niche Scout &amp; Jobs</button>
    <button class="nav-item" type="button" data-screen="portfolio">Portfolio FinOps</button>
    <div class="nav-label">Hệ thống</div>
    <button class="nav-item" type="button" data-screen="weights">Trọng số chấm điểm</button>
  </nav>
  <main class="content">
    <div class="error-banner" id="error-banner" role="alert"></div>
    <!-- one block per id: opportunities, report, alerts, scout, portfolio, weights -->
    <section class="screen" id="screen-opportunities">
      <div class="screen-head">
        <div><h1>Cơ hội &amp; Review</h1><p class="screen-summary" data-guide-summary="opportunities"></p></div>
        <button class="guide-btn" type="button" data-action="open-guide" data-guide="opportunities">? Hướng dẫn <kbd>?</kbd></button>
      </div>
      <div class="kpi-grid"><!-- existing 4 KPI cards, class kpi/label/value/sub --></div>
      <div id="tab-opportunities"></div>
    </section>
    <!-- report, alerts, scout, portfolio: same head; body keeps the existing container id (tab-report, tab-alerts, tab-scout, tab-portfolio) -->
    <section class="screen" id="screen-weights" hidden>
      <div class="screen-head">
        <div><h1>Trọng số chấm điểm</h1><p class="screen-summary" data-guide-summary="weights"></p></div>
        <button class="guide-btn" type="button" data-action="open-guide" data-guide="weights">? Hướng dẫn <kbd>?</kbd></button>
      </div>
      <div class="card">
        <div id="weights-box" class="muted">Đang tải...</div>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
          <button class="btn primary" type="button" data-action="calibrate">Calibrate Weights</button>
          <button class="btn" type="button" data-action="cleanup">Dọn raw text &gt; 180 ngày</button>
        </div>
      </div>
    </section>
  </main>
</div>
```

Write all six `<section>` blocks out in full; the comments above mark where the existing bodies go. Keep the existing modals and `#toast`, restyled with `.modal-backdrop/.modal/.toast`.

- [ ] **Step 3: JS changes (keep everything else)**

- **Screens:**
  - Replace `switchTab(tab)` with `showScreen(id)`:
    - set `state.activeTab = id`;
    - toggle `hidden` on `.screen`;
    - set `aria-current="page"` on the matching `.nav-item`;
    - `history.replaceState(null, '', '#' + id)`;
    - run the same per-screen loaders as before (`loadReport`, `renderAlertsTab`, `renderScoutTab`, `renderPortfolioTab`; `weights` calls `renderSidebar()`).
  - On load: `showScreen(SCREENS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'opportunities')`, with `const SCREENS = ['opportunities','report','alerts','scout','portfolio','weights']`.
- **Watch selector:** `renderSidebar()` fills `#watch-select` (`<option value=slug>slug — VN/US · active</option>`, selected = `state.selectedSlug`) instead of `#watch-list`, and still renders `#weights-box`.
- **Delegated click handler:** add cases
  - `select-watch` (change event on `#watch-select` → `selectWatch(value)`)
  - `new-watch` → `openWatchModal()`
  - `job` → `triggerJob(kind, btn)`
  - `refresh` → `refreshAll()`
  - `calibrate` → `runCalibrate(btn)`
  - `cleanup` → `triggerCleanup()`
  - nav clicks `[data-screen]` → `showScreen`
  - Remove the old header/sidebar inline `onclick` attributes.
- **Guide summaries:** after `refreshAll` starts, `fetch('/api/guides')` once and set each `[data-guide-summary=id]` textContent to the summary. On failure leave it empty; no banner.
- **Guide drawer:** `GuideDrawer.attach({ getCurrentScreen: () => state.activeTab })` after DOM ready.
- **Pills:** map verdict/status to classes `ok|warn|danger|info` per DESIGN.md "Status semantics", e.g. `BUILD→ok`, `REVIEW→warn`, `SKIP→danger`; review buttons use `.selected-ok|selected-warn|selected-danger`.

- [ ] **Step 4: Page-specific CSS kept inline (small)**

```html
<style>
  .opp-header { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .opp-title { margin: 0 0 4px; font-size: 16px; }
  .opp-score { text-align: right; min-width: 80px; }
  .opp-score .num { font-size: 22px; font-weight: 600; }
  .meta-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 13px; color: var(--ink-muted); margin: 8px 0 12px; }
  .review-bar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding-top: 10px; border-top: 1px solid var(--border); }
  .note-input { flex: 1; min-width: 180px; }
  .cell-actions { display: flex; gap: 6px; flex-wrap: wrap; }
</style>
```

- [ ] **Step 5: Run tests**

Run: `.venv/bin/python -m pytest tests/test_dashboard_shell.py -q && .venv/bin/python -m pytest -q`
Expected: 4 passed; full suite green.

- [ ] **Step 6: Browser verification (local data)**

Start: `docker compose up -d mongo` and `MONGODB_URI=mongodb://localhost:27017 .venv/bin/uvicorn app.main:app --port 8099`. Then, with Playwright MCP on `http://localhost:8099/ui`, check:
1. Each of the 6 nav items shows its screen, and the summary text is filled.
2. `/ui#weights` reload opens Trọng số; `/ui#nope` falls back to Cơ hội.
3. The guide button and `?` open the drawer with the right title. Esc and a scrim click close it, and focus returns to the button.
4. Typing `?` inside a review note does not open the drawer.
5. Changing `#watch-select` reloads the opportunities.
6. Error banner: block `/api/quota`, and the banner shows while the rest renders.
7. No console errors. No horizontal scroll at 1440, 1024 or 390px.

Record results in the commit message body.

- [ ] **Step 7: Commit**

```bash
git add app/ui_templates/dashboard.html tests/test_dashboard_shell.py
git commit -m "feat(ui): style B shell with left nav, watch selector and per-screen guide drawer"
```

---

### Task 5: MCP tool `get_operating_guide`

**Files:**
- Modify: `mcp_server/server.py` (inside `build_mcp_server`), `tests/test_part3_deep_dive_mcp.py` (expected tool set)
- Test: `tests/test_guides.py` (new MCP tests)

**Interfaces:**
- Consumes: `app.guides.get_guides()`
- Produces: MCP tool `get_operating_guide(screen: str | None = None) -> dict`
  - `{"guides": [summary...]}` when called with no screen;
  - `{"id","title","summary","markdown"}` for a known screen;
  - `{"error", "valid_screens"}` for an unknown screen.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_guides.py`)

```python
import asyncio


def _mcp_call(name, args):
    from mcp_server.server import build_mcp_server

    server = build_mcp_server(db=object(), settings=None)
    result = asyncio.run(server.call_tool(name, args))
    # FastMCP returns (content, structured) or content list depending on version; normalize to the dict payload
    structured = result[1] if isinstance(result, tuple) else None
    if isinstance(structured, dict):
        return structured.get("result", structured)
    import json

    return json.loads(result[0].text if not isinstance(result, tuple) else result[0][0].text)


def test_mcp_lists_guides():
    out = _mcp_call("get_operating_guide", {})
    assert {g["id"] for g in out["guides"]} == set(load_guides())


def test_mcp_returns_guide_markdown():
    out = _mcp_call("get_operating_guide", {"screen": "weights"})
    assert out["id"] == "weights" and "## Quy trình" in out["markdown"]


def test_mcp_unknown_screen_lists_valid():
    out = _mcp_call("get_operating_guide", {"screen": "nope"})
    assert "error" in out and "weights" in out["valid_screens"]
```

Run: `.venv/bin/python -m pytest tests/test_guides.py -k mcp -q`
Expected: FAIL (tool not registered).

- [ ] **Step 2: Implement** (in `build_mcp_server`, after the other tools)

```python
    @mcp.tool()
    async def get_operating_guide(screen: str | None = None) -> dict[str, Any]:
        """How to operate each dashboard screen: purpose, steps, metric meanings, costs and the API calls to use."""
        from app.guides import get_guides

        guides = get_guides()
        if screen is None:
            return {"guides": [g.summary_dict() for g in sorted(guides.values(), key=lambda g: g.order)]}
        guide = guides.get(screen)
        if guide is None:
            return {"error": f"Unknown screen {screen!r}", "valid_screens": sorted(guides)}
        return {"id": guide.id, "title": guide.title, "summary": guide.summary, "markdown": guide.markdown}
```

Add `"get_operating_guide"` to the expected set in `tests/test_part3_deep_dive_mcp.py`.

- [ ] **Step 3: Run tests**

Run: `.venv/bin/python -m pytest tests/test_guides.py tests/test_part3_deep_dive_mcp.py -q && .venv/bin/python -m pytest -q`
Expected: all pass. If `_mcp_call` normalization does not match the installed FastMCP return type, adjust only the helper. Inspect it with `print(type(result), result)` once.

- [ ] **Step 4: Commit**

```bash
git add mcp_server/server.py tests/test_guides.py tests/test_part3_deep_dive_mcp.py
git commit -m "feat(mcp): get_operating_guide tool exposes screen guides to agents"
```

---

### Task 6: Quality gates (contrast, anti-slop, independent critic)

**Files:**
- Create: `docs/ui-review/2026-12-22/` (PNG screenshots + `critic-verdict.json`), add `docs/ui-review/` to `.gitignore`
- Modify: only UI files, as the critic requires

**Interfaces:**
- Consumes: running app from Task 4 Step 6.

- [ ] **Step 1: Contrast**

Run: `node /home/quanpv/project/landing-page-platform/scripts/harness/contrast-check.mjs app/static/ui-kit/tokens.css`
Expected: exit 0. Also `pytest tests/test_ui_kit.py -q` passes.

- [ ] **Step 2: Anti-slop checklist**

Grep `dashboard.html` and the kit for:
- emoji characters: `grep -P "[\x{1F300}-\x{1FAFF}]"` must find nothing;
- `Submit|Click here|Learn more`: must find nothing;
- `indigo|violet|#6366f1|#8b5cf6`: must find nothing.

Fix any hits.

- [ ] **Step 3: Screenshots**

With Playwright MCP against `http://localhost:8099/ui`, capture each of the 6 screens plus the open drawer on `opportunities`, at 1440×900, 1024×768 and 390×844. That is 21 PNGs, saved as `docs/ui-review/2026-12-22/<screen>-<width>.png`.

- [ ] **Step 4: Independent critic**

Dispatch a subagent with model `opus`. Its prompt is the content of `/home/quanpv/project/landing-page-platform/.claude/agents/design-reviewer.md`, adapted. The deliverable is an internal dashboard, not a landing page, so the CRO axes become "task clarity" and "guide usefulness". Give it:
- the PNG paths;
- `DESIGN.md`;
- the spec.

Require 6 axes scored 1–10: hierarchy, typography, color & contrast, layout & responsiveness, task clarity, guide usefulness. Also require a list of concrete defects with screenshot names. It writes nothing; save its verdict to `docs/ui-review/2026-12-22/critic-verdict.json`.

- [ ] **Step 5: Iterate**

For every axis < 8 or any defect marked blocking: fix it, re-run the tests, re-capture only the affected screenshots, and re-run the critic with the same rubric. Stop when all axes are ≥ 8 and nothing is blocking.

- [ ] **Step 6: Commit fixes**

```bash
git add app/ui_templates/dashboard.html app/static/ui-kit DESIGN.md .gitignore
python scripts/ui_kit_checksums.py --write && git add DESIGN.md
git commit -m "fix(ui): address independent design review (all axes >= 8)"
```

---

## Handoff to seo and deploy

- seo plan Task 1 copies the final ui-kit with `scripts/sync-ui-kit.sh`, so finish Task 6 first.
- Deploy only after the owner approves the screenshots: `railway up -s research-agent-platform --detach`. Then check:
  - `https://research.noxalpha.com/ui` (behind Access);
  - the direct origin still returns 403;
  - `/api/guides` responds through Access.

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
- `tokens.css` sha256 `36f3ebe2e64bc9c540c590c9d7c04d014bc29fb302524bfb02d05250322d5374`
- `components.css` sha256 `5a04e7bf4bbc410d293c283893da9f8ec8fedfb8852258be5801c0d67674495b`
- `guide-drawer.js` sha256 `407d399144d7aac2b94f5fa374e18c69a56edf86eb58de96958bd0ee5c0defdc`
<!-- ui-kit-checksums:end -->

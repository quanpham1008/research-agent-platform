"""Run pure dashboard JS logic under Node ESM to pin UX, XSS & P0-fix invariants."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = ROOT / "app" / "static" / "dashboard"
LOGIC_PATH = (DASHBOARD_DIR / "logic.js").as_uri()
STATE_PATH = (DASHBOARD_DIR / "state.js").as_uri()
API_PATH = (DASHBOARD_DIR / "api.js").as_uri()
UI_PATH = (DASHBOARD_DIR / "ui.js").as_uri()
OPPS_SCREEN_PATH = (DASHBOARD_DIR / "screens" / "opportunities.js").as_uri()
ALERTS_SCREEN_PATH = (DASHBOARD_DIR / "screens" / "alerts.js").as_uri()
JOBS_POLLER_PATH = (DASHBOARD_DIR / "jobs-poller.js").as_uri()
DETAIL_DRAWER_PATH = (DASHBOARD_DIR / "detail-drawer.js").as_uri()
MODALS_PATH = (DASHBOARD_DIR / "modals.js").as_uri()
MAIN_PATH = (DASHBOARD_DIR / "main.js").as_uri()
DASHBOARD_HTML_PATH = ROOT / "app" / "ui_templates" / "dashboard.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _run_node(expr: str, *, module_path: str = LOGIC_PATH, alias: str = "L"):
    script = f"""
import * as {alias} from {json.dumps(module_path)};
const result = (() => {{ {expr} }})();
console.log(JSON.stringify(result));
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def test_alerts_without_a_watch_are_always_in_scope():
    res = _run_node("""
return L.scopedAlerts([
  { kind: 'quota_warning', watch_slug: null },
  { kind: 'connector_paused' },
  { kind: 'opportunity_build', watch_slug: 'personal-finance' },
  { kind: 'opportunity_build', watch_slug: 'other' }
], 'watch', 'personal-finance').map(a => a.kind);
""")
    assert res == ["quota_warning", "connector_paused", "opportunity_build"]


def test_calibrate_readiness_uses_live_reviews_and_postmortems_avoiding_deadlock():
    res = _run_node("""
const reviews = {
  'w:c1': { label: 'approve' }, 'w:c2': { label: 'approve' },
  'w:c3': { label: 'approve' }, 'w:c4': { label: 'watch' },
  'w:c5': { label: 'reject' }, 'w:c6': { label: 'reject' },
};
const postmortems = [{ outcome: 'scale' }, { outcome: 'pivot' }];
return L.computeCalibrateReadiness(null, reviews, postmortems);
""")
    assert res["ready"] is True
    assert res["positiveCount"] == 4
    assert res["negativeCount"] == 2
    assert res["totalDecisive"] == 6
    assert res["minRequired"] == 6
    assert res["reviewApprove"] == 3
    assert res["reviewReject"] == 2
    assert res["postmortemScale"] == 1
    assert res["postmortemKill"] == 0


def test_calibrate_readiness_normalizes_bootstrap_snake_case_and_enforces_both_classes():
    res = _run_node("""
const fromBootstrap = L.computeCalibrateReadiness({
  positive_count: 5,
  negative_count: 2,
  total_decisive: 7,
  min_required: 6,
  ready: true,
  review_approve: 4,
  review_reject: 2,
  postmortem_scale: 1,
  postmortem_kill: 0,
}, {}, []);

const onlyPositive = L.computeCalibrateReadiness(null, {
  'w:1': { label: 'approve' }, 'w:2': { label: 'approve' }, 'w:3': { label: 'approve' },
  'w:4': { label: 'approve' }, 'w:5': { label: 'approve' }, 'w:6': { label: 'approve' },
}, []);

const tooFew = L.computeCalibrateReadiness(null, {
  'w:1': { label: 'approve' }, 'w:2': { label: 'reject' },
}, []);

return { fromBootstrap, onlyPositive, tooFew };
""")
    assert res["fromBootstrap"] == {
        "ready": True,
        "positiveCount": 5,
        "negativeCount": 2,
        "totalDecisive": 7,
        "minRequired": 6,
        "reviewApprove": 4,
        "reviewReject": 2,
        "postmortemScale": 1,
        "postmortemKill": 0,
    }
    assert res["onlyPositive"]["ready"] is False
    assert res["onlyPositive"]["totalDecisive"] == 6
    assert res["tooFew"]["ready"] is False
    assert res["tooFew"]["totalDecisive"] == 2


def test_all_10_alert_kinds_mapped_with_correct_severity_tone():
    res = _run_node("""
const kinds = [
  ['opportunity_build', 'high'], ['cluster_rising', 'info'], ['connector_paused', 'warning'],
  ['quota_warning', 'warning'], ['quota_exhausted', 'high'], ['finops_anomaly', 'high'],
  ['finops_margin_breach', 'high'], ['finops_override_breach', 'high'],
  ['validation_decision', 'high'], ['studio_weekly_digest', 'info'],
];
const mapped = kinds.map(([k, s]) => ({ kind: k, ...L.alertMeta(k, s) }));
const fallbackHigh = L.alertMeta('unknown_custom_alert', 'high');
const fallbackWarn = L.alertMeta('unknown_warn_alert', 'warning');
return { mapped, fallbackHigh, fallbackWarn };
""")
    by_kind = {r["kind"]: r for r in res["mapped"]}
    assert by_kind["finops_anomaly"]["tone"] == "danger"
    assert by_kind["finops_margin_breach"]["tone"] == "danger"
    assert by_kind["finops_override_breach"]["tone"] == "danger"
    assert by_kind["quota_exhausted"]["tone"] == "danger"
    assert by_kind["connector_paused"]["tone"] == "warn"
    assert by_kind["quota_warning"]["tone"] == "warn"
    assert by_kind["opportunity_build"]["tone"] == "ok"
    assert all(r["label"] != r["kind"] for r in res["mapped"])
    assert res["fallbackHigh"]["tone"] == "danger"
    assert res["fallbackWarn"]["tone"] == "warn"


def test_filter_opportunities_and_watch_stage_and_sparkline_and_slugify():
    res = _run_node("""
const opps = [
  { cluster_slug: 'sync', title: 'Sync Loss', latest_score: 75, latest_verdict: 'BUILD', growth_pct: 40, unique_authors: 12, top_terms: ['backup'] },
  { cluster_slug: 'ads', title: 'Too Many Ads', latest_score: 52, latest_verdict: 'REVIEW', growth_pct: -5, unique_authors: 30, top_terms: ['banner'] },
];
const filtered = L.filterOpportunities(opps, { 'w:sync': { label: 'approve' } }, { verdict: 'BUILD', review: 'approve', query: 'backup', sort: 'score' });
const stage = L.computeWatchStage({ slug: 'w', opportunity_count: 2, has_report: true }, opps, { 'w:sync': { label: 'approve' } }, []);
const spark = L.buildSparklineData([{ week: '2026-W50', mentions: 4 }, { week: '2026-W51', mentions: 9 }, { week: '2026-W52', mentions: 14 }]);
return {
  filteredSlugs: filtered.map(o => o.cluster_slug),
  stageStep: stage.currentStep,
  sparkHasPath: spark.path.startsWith('M'),
  slug: L.slugify('Quản lý Chi tiêu & Sổ nợ 2026!'),
  slugD: L.slugify('Đầu tư & Địa ốc đắt giá'),
};
""")
    assert res["filteredSlugs"] == ["sync"]
    assert res["stageStep"] == 4
    assert res["sparkHasPath"] is True
    assert res["slug"] == "quan-ly-chi-tieu-so-no-2026"
    assert res["slugD"] == "dau-tu-dia-oc-dat-gia"


def test_filter_opportunities_sorts_and_handles_legacy_clusters_and_unreviewed():
    res = _run_node("""
const legacyOpps = [
  { cluster_slug: 'a', title: 'Alpha', latest_score: 60, latest_verdict: 'REVIEW', unique_authors: 5 },
  { cluster_slug: 'b', title: 'Beta', latest_score: 80, latest_verdict: 'BUILD', growth_pct: 25, unique_authors: 20 },
  { cluster_slug: 'c', title: 'Gamma', latest_score: 45, latest_verdict: 'SKIP', growth_pct: 90, unique_authors: 12 },
];
const reviews = { 'w:b': { label: 'approve' } };
return {
  byGrowth: L.filterOpportunities(legacyOpps, reviews, { sort: 'growth', watchSlug: 'w' }).map(o => o.cluster_slug),
  byAuthors: L.filterOpportunities(legacyOpps, reviews, { sort: 'authors', watchSlug: 'w' }).map(o => o.cluster_slug),
  unreviewed: L.filterOpportunities(legacyOpps, reviews, { review: 'unreviewed', watchSlug: 'w' }).map(o => o.cluster_slug),
  stageNoWatch: L.computeWatchStage(null, [], {}, []).currentStep,
  stageNeedsCollect: L.computeWatchStage({ slug: 'w', opportunity_count: 0, has_report: false }, [], {}, []).currentStep,
  stageAnalyzing: L.computeWatchStage({ slug: 'w', opportunity_count: 0, has_report: false }, [], {}, [{ job: 'analyze', watch_slug: 'w', status: 'running' }]).currentStep,
  sparkEmpty: L.buildSparklineData([]),
  sparkSingle: L.buildSparklineData([{ week: '2026-W52', mentions: 5 }]),
  sparkFlat: L.buildSparklineData([{ week: '2026-W51', mentions: 5 }, { week: '2026-W52', mentions: 5 }]),
};
""")
    assert res["byGrowth"] == ["c", "b", "a"]
    assert res["byAuthors"] == ["b", "c", "a"]
    assert res["unreviewed"] == ["a", "c"]
    assert res["stageNoWatch"] == 1
    assert res["stageNeedsCollect"] == 2
    assert res["stageAnalyzing"] == 3
    assert res["sparkEmpty"]["path"] == ""
    assert res["sparkSingle"]["path"].startswith("M")
    assert res["sparkFlat"]["path"].startswith("M")


def test_growth_sort_breaks_null_ties_by_descending_latest_score():
    res = _run_node("""
const legacyOpps = [
  { cluster_slug: 'low-null', title: 'Low', latest_score: 40, latest_verdict: 'REVIEW' },
  { cluster_slug: 'high-null', title: 'High', latest_score: 88, latest_verdict: 'BUILD', growth_pct: null },
  { cluster_slug: 'mid-null', title: 'Mid', latest_score: 65, latest_verdict: 'REVIEW', growth_pct: undefined },
  { cluster_slug: 'has-growth', title: 'Has Growth', latest_score: 50, latest_verdict: 'REVIEW', growth_pct: 12 },
];
return L.filterOpportunities(legacyOpps, {}, { sort: 'growth' }).map(o => o.cluster_slug);
""")
    assert res == ["has-growth", "high-null", "mid-null", "low-null"]


def test_modal_keydown_does_not_steal_tab_or_escape_when_guide_drawer_is_open():
    script = f"""
const listeners = {{}};
let focusedEl = null;
let modalOpen = true;
const btn1 = {{
  focus: () => {{ focusedEl = 'btn1'; }},
  hasAttribute: () => false,
  getAttribute: () => null,
  getClientRects: () => [{{ width: 10, height: 10 }}],
}};
const dialog = {{
  querySelectorAll: () => [btn1],
  contains: () => false,
}};
const backdrop = {{
  classList: {{
    contains: (c) => (c === 'open' ? modalOpen : c === 'modal-backdrop'),
    remove: (c) => {{ if (c === 'open') modalOpen = false; }},
  }},
  setAttribute: () => {{}},
  querySelector: () => dialog,
}};
globalThis.document = {{
  addEventListener: (ev, fn) => {{ listeners[ev] = fn; }},
  querySelectorAll: () => (modalOpen ? [backdrop] : []),
  activeElement: {{}},
}};
globalThis.window = {{ GuideDrawer: {{ isOpen: () => true }} }};

const U = await import({json.dumps(UI_PATH)});
U.initModals();

let tabPrevented = false;
listeners.keydown({{ key: 'Tab', shiftKey: false, preventDefault: () => {{ tabPrevented = true; }} }});
let escPrevented = false;
listeners.keydown({{ key: 'Escape', preventDefault: () => {{ escPrevented = true; }} }});
const whileGuideOpen = {{ tabPrevented, escPrevented, focusedEl, modalOpen }};

globalThis.window.GuideDrawer.isOpen = () => false;
let tabPreventedClosed = false;
listeners.keydown({{ key: 'Tab', shiftKey: false, preventDefault: () => {{ tabPreventedClosed = true; }} }});
let escPreventedClosed = false;
listeners.keydown({{ key: 'Escape', preventDefault: () => {{ escPreventedClosed = true; }} }});
const afterGuideClosed = {{
  tabPrevented: tabPreventedClosed,
  escPrevented: escPreventedClosed,
  focusedEl,
  modalOpen,
}};

console.log(JSON.stringify({{ whileGuideOpen, afterGuideClosed }}));
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["whileGuideOpen"] == {
        "tabPrevented": False,
        "escPrevented": False,
        "focusedEl": None,
        "modalOpen": True,
    }
    assert res["afterGuideClosed"] == {
        "tabPrevented": True,
        "escPrevented": True,
        "focusedEl": "btn1",
        "modalOpen": False,
    }


def test_esc_and_code_spans_prevent_xss_and_handle_edge_values():
    res = _run_node("""
return {
  script: L.esc('<script>alert(1)</script>'),
  img: L.esc('<img src=x onerror="alert(\\'xss\\')">'),
  nullVal: L.esc(null),
  undefVal: L.esc(undefined),
  zeroVal: L.esc(0),
  codeSpans: L.codeSpans('Run `<script>x</script>` & check `ok`'),
};
""")
    assert "<script>" not in res["script"]
    assert res["script"] == "&lt;script&gt;alert(1)&lt;/script&gt;"
    assert "<img" not in res["img"]
    assert "&quot;" in res["img"] and "&#39;" in res["img"]
    assert res["nullVal"] == ""
    assert res["undefVal"] == ""
    assert res["zeroVal"] == "0"
    assert res["codeSpans"] == "Run <code>&lt;script&gt;x&lt;/script&gt;</code> &amp; check <code>ok</code>"


def test_state_store_cache_ttl_invalidation_and_sequence_guards():
    res = _run_node(
        """
S.markLoaded('alerts');
S.markLoaded('opportunities:finance');
S.markLoaded('opportunities:health');
const freshBefore = S.isFresh('alerts', 30000);
S.invalidate(['alerts', 'opportunities:*']);
const freshAfter = S.isFresh('alerts', 30000);
const freshOppAfter = S.isFresh('opportunities:finance', 30000);
const s1 = S.nextSeq('watch');
const s2 = S.nextSeq('watch');
return {
  freshBefore,
  freshAfter,
  freshOppAfter,
  s1Current: S.isCurrentSeq('watch', s1),
  s2Current: S.isCurrentSeq('watch', s2),
};
""",
        module_path=STATE_PATH,
        alias="S",
    )
    assert res["freshBefore"] is True
    assert res["freshAfter"] is False
    assert res["freshOppAfter"] is False
    assert res["s1Current"] is False
    assert res["s2Current"] is True


def test_dashboard_css_uses_only_style_b_tokens_with_no_raw_hex():
    css = (DASHBOARD_DIR / "dashboard.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css), "dashboard.css must consume var(--*) tokens only (no raw hex)"
    lower = css.lower()
    for banned in ("indigo", "violet", "purple"):
        assert banned not in lower


def test_dashboard_css_enforces_hidden_attribute_over_display_rules():
    css = (DASHBOARD_DIR / "dashboard.css").read_text(encoding="utf-8")
    assert re.search(
        r"\[hidden\]\s*\{[^}]*display\s*:\s*none\s*!important\s*;?",
        css,
        re.IGNORECASE,
    ), "dashboard.css must declare [hidden] { display: none !important; } so author display rules cannot defeat hidden"


def test_all_dashboard_js_modules_pass_node_syntax_check():
    js_files = sorted(DASHBOARD_DIR.rglob("*.js"))
    assert len(js_files) >= 12
    for path in js_files:
        proc = subprocess.run(
            ["node", "--check", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"node --check failed for {path}: {proc.stderr}"


def test_opportunities_kpis_and_stepper_ignore_stale_watch_and_stale_alerts():
    script = f"""
const elements = {{}};
const makeEl = (id) => {{
  const el = {{ id, textContent: '', innerHTML: '', hidden: false }};
  elements[id] = el;
  return el;
}};
for (const id of [
  'kpi-watches', 'kpi-watch-selected', 'kpi-opps', 'kpi-builds',
  'kpi-reviews', 'kpi-cal-method', 'kpi-alerts', 'kpi-alerts-scope', 'opp-stepper',
]) {{
  makeEl(id);
}}
globalThis.document = {{
  getElementById: (id) => elements[id] || null,
}};

const S = await import({json.dumps(STATE_PATH)});
const O = await import({json.dumps(OPPS_SCREEN_PATH)});

S.state.watches = [
  {{ slug: 'watch-a', name: 'A', active: true, opportunity_count: 2, build_count: 1, has_report: true }},
  {{ slug: 'watch-b', name: 'B', active: true, opportunity_count: 0, build_count: 0, has_collected: false, has_report: false }},
];
S.state.opportunitiesByWatch = {{
  'watch-a': [
    {{ cluster_slug: 'c1', title: 'C1', latest_verdict: 'BUILD', latest_score: 80 }},
    {{ cluster_slug: 'c2', title: 'C2', latest_verdict: 'REVIEW', latest_score: 60 }},
  ],
}};
// Simulate stale state.opportunities left over from watch-a after switching to watch-b
S.state.opportunities = S.state.opportunitiesByWatch['watch-a'];
S.state.selectedSlug = 'watch-b';
S.state.alertScope = 'watch';
S.state.alerts = [{{ _id: 'a1', watch_slug: 'watch-b', acknowledged: false }}];
S.state.alertsSummary = {{
  unacknowledged_total: 4,
  unacknowledged_by_watch: {{ 'watch-b': 2 }},
  unacknowledged_global: 1,
}};

O.renderKPIs();
O.renderStepper();
const switchedToB = {{
  opps: elements['kpi-opps'].textContent,
  builds: elements['kpi-builds'].textContent,
  alertsStaleList: elements['kpi-alerts'].textContent,
  stepperHasCollectCta: elements['opp-stepper'].innerHTML.includes('Bắt đầu Thu thập'),
  stepperShowsStep4: elements['opp-stepper'].innerHTML.includes('1 cụm BUILD'),
}};

// Once alerts are loaded & marked fresh with a capped list (e.g. 100 items while summary has 176),
// state.alertsSummary MUST remain the single authoritative source (no truncation!)
S.state.alertsSummary = {{
  unacknowledged_total: 176,
  unacknowledged_by_watch: {{ 'watch-b': 120 }},
  unacknowledged_global: 5,
}};
S.state.alerts = Array.from({{ length: 100 }}, (_, i) => ({{
  _id: `a-${{i}}`,
  watch_slug: 'watch-b',
  acknowledged: false,
}}));
S.markLoaded('alerts');
O.renderKPIs();
const afterAlertsLoadedWatchScope = elements['kpi-alerts'].textContent;

S.state.alertScope = 'all';
O.renderKPIs();
const afterAlertsLoadedAllScope = elements['kpi-alerts'].textContent;

// Fallback to scopedAlerts(state.alerts) ONLY when state.alertsSummary is null/absent
S.state.alertsSummary = null;
S.state.alertScope = 'watch';
S.state.alerts = [{{ _id: 'only-1', watch_slug: 'watch-b', acknowledged: false }}];
O.renderKPIs();
const whenSummaryNull = elements['kpi-alerts'].textContent;

console.log(JSON.stringify({{
  switchedToB,
  afterAlertsLoadedWatchScope,
  afterAlertsLoadedAllScope,
  whenSummaryNull,
}}));
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["switchedToB"] == {
        "opps": "0",
        "builds": "0 BUILD",
        "alertsStaleList": "3",
        "stepperHasCollectCta": True,
        "stepperShowsStep4": False,
    }
    assert res["afterAlertsLoadedWatchScope"] == "125"
    assert res["afterAlertsLoadedAllScope"] == "176"
    assert res["whenSummaryNull"] == "1"


def test_detail_drawer_retry_and_modal_launch_restore_focus_to_visible_card_button():
    script = f"""
const makeClassList = (initial = []) => {{
  const set = new Set(initial);
  return {{
    add: (...c) => c.forEach((x) => set.add(x)),
    remove: (...c) => c.forEach((x) => set.delete(x)),
    contains: (c) => set.has(c),
  }};
}};

let activeEl = null;
const makeEl = (tag, id = '') => {{
  const attrs = {{}};
  const el = {{
    tagName: tag.toUpperCase(),
    id,
    className: '',
    classList: makeClassList(),
    hidden: false,
    disabled: false,
    isConnected: true,
    style: {{}},
    textContent: '',
    innerHTML: '',
    children: [],
    dataset: {{}},
    append(...nodes) {{
      this.children.push(...nodes);
    }},
    setAttribute(k, v) {{
      attrs[k] = String(v);
      if (k === 'id') this.id = String(v);
    }},
    getAttribute(k) {{
      return k in attrs ? attrs[k] : null;
    }},
    hasAttribute(k) {{
      return k in attrs;
    }},
    removeAttribute(k) {{
      delete attrs[k];
    }},
    addEventListener() {{}},
    querySelector() {{
      return null;
    }},
    querySelectorAll() {{
      return [];
    }},
    getClientRects() {{
      return [{{ width: 10, height: 10 }}];
    }},
    focus() {{
      activeEl = this;
    }},
  }};
  return el;
}};

const byId = {{}};
const modalCloseBtn = makeEl('button', 'dd-close-btn');
const ddDialog = makeEl('div', 'dd-dialog');
ddDialog.querySelectorAll = () => [modalCloseBtn];
const ddModal = makeEl('div', 'deep-dive-modal');
ddModal.classList.add('modal-backdrop');
ddModal.querySelector = (sel) => (sel === '[role="dialog"]' ? ddDialog : null);
byId['deep-dive-modal'] = ddModal;
for (const id of ['dd-title', 'dd-meta', 'dd-citation-banner', 'dd-prose', 'dd-raw', 'dd-toggle-btn', 'toast']) {{
  byId[id] = makeEl('div', id);
}}
const expCloseBtn = makeEl('button', 'exp-close-btn');
const expDialog = makeEl('div', 'exp-dialog');
expDialog.querySelectorAll = () => [expCloseBtn];
const expModal = makeEl('div', 'experiment-modal');
expModal.classList.add('modal-backdrop');
expModal.querySelector = (sel) => (sel === '[role="dialog"]' ? expDialog : null);
byId['experiment-modal'] = expModal;

const docEl = makeEl('html');
const body = makeEl('body');

globalThis.document = {{
  documentElement: docEl,
  body,
  get activeElement() {{
    return activeEl;
  }},
  createElement: (tag) => makeEl(tag),
  getElementById: (id) => byId[id] || null,
  addEventListener: () => {{}},
  querySelector: () => null,
  querySelectorAll: () => [],
}};
globalThis.window = {{ GuideDrawer: {{ isOpen: () => false }} }};

let clusterCalls = 0;
globalThis.fetch = async (url) => {{
  if (url.includes('/clusters/')) {{
    clusterCalls += 1;
    if (clusterCalls === 1) {{
      return new Response(JSON.stringify({{ detail: 'temporary failure' }}), {{
        status: 500,
        headers: {{ 'content-type': 'application/json' }},
      }});
    }}
    return new Response(JSON.stringify({{
      cluster: {{ cluster_slug: 'c1', title: 'Cluster 1', latest_score: 80, latest_verdict: 'BUILD' }},
      weekly_metrics: [],
    }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  if (url.includes('/deep-dive')) {{
    return new Response(JSON.stringify({{
      cluster_title: 'Cluster 1',
      mode: 'deterministic',
      score: 80,
      verdict: 'BUILD',
      markdown: '# Report',
      html: '<h1>Report</h1>',
      citation_audit: {{ passed: true, verified_count: 1, dropped_count: 0, dropped_reasons: [] }},
    }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  return new Response('[]', {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
}};

const S = await import({json.dumps(STATE_PATH)});
const D = await import({json.dumps(DETAIL_DRAWER_PATH)});
const M = await import({json.dumps(MODALS_PATH)});
const U = await import({json.dumps(UI_PATH)});

S.state.selectedSlug = 'finance';

const cardBtn = makeEl('button', 'card-detail-btn');
const retryBtn = makeEl('button', 'drawer-retry-btn');
const drawerDdBtn = makeEl('button', 'drawer-dd-btn');
const directDdBtn = makeEl('button', 'card-dd-btn');

// 1. Open drawer from cardBtn (first fetch fails)
await D.openClusterDetailDrawer('finance', 'c1', cardBtn);
// 2. Click retry inside open drawer (must NOT overwrite lastFocus with transient retryBtn)
retryBtn.isConnected = false;
await D.openClusterDetailDrawer('finance', 'c1', retryBtn);
D.closeClusterDetailDrawer();
const focusAfterRetryClose = activeEl?.id;

// 3. Re-open drawer from cardBtn, then launch Deep-Dive via drawer button with onBeforeOpen + focusTrigger: null
await D.openClusterDetailDrawer('finance', 'c1', cardBtn);
await M.openDeepDiveModal('c1', drawerDdBtn, {{
  onBeforeOpen: D.closeClusterDetailDrawer,
  focusTrigger: null,
}});
U.closeModal('deep-dive-modal');
const focusAfterDrawerDeepDive = activeEl?.id;

// 4. Re-open drawer from cardBtn, launch Deep-Dive with onBeforeOpen only (default null focusTrigger)
await D.openClusterDetailDrawer('finance', 'c1', cardBtn);
await M.openDeepDiveModal('c1', drawerDdBtn, {{
  onBeforeOpen: D.closeClusterDetailDrawer,
}});
U.closeModal('deep-dive-modal');
const focusAfterDrawerDeepDiveDefault = activeEl?.id;

// 5. Launch Deep-Dive directly from card button (no onBeforeOpen) -> returns focus to directDdBtn
await M.openDeepDiveModal('c1', directDdBtn);
U.closeModal('deep-dive-modal');
const focusAfterDirectDeepDive = activeEl?.id;

// 6. Re-open drawer from cardBtn, close drawer then open experiment modal with null trigger -> returns focus to cardBtn
await D.openClusterDetailDrawer('finance', 'c1', cardBtn);
D.closeClusterDetailDrawer();
U.openModal('experiment-modal', null);
U.closeModal('experiment-modal');
const focusAfterDrawerExperiment = activeEl?.id;

console.log(JSON.stringify({{
  focusAfterRetryClose,
  focusAfterDrawerDeepDive,
  focusAfterDrawerDeepDiveDefault,
  focusAfterDirectDeepDive,
  focusAfterDrawerExperiment,
}}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res == {
        "focusAfterRetryClose": "card-detail-btn",
        "focusAfterDrawerDeepDive": "card-detail-btn",
        "focusAfterDrawerDeepDiveDefault": "card-detail-btn",
        "focusAfterDirectDeepDive": "card-dd-btn",
        "focusAfterDrawerExperiment": "card-detail-btn",
    }


def test_main_js_nav_badges_clear_hidden_text_and_respect_alerts_freshness():
    script = f"""
const byId = {{}};
const makeEl = (id) => {{
  const el = {{
    id,
    textContent: '0',
    innerHTML: '',
    className: '',
    hidden: false,
    disabled: false,
    style: {{}},
    dataset: {{}},
    value: '',
    addEventListener() {{}},
    setAttribute() {{}},
    removeAttribute() {{}},
    closest() {{ return null; }},
  }};
  byId[id] = el;
  return el;
}};

for (const id of [
  'watch-select', 'job-status-pill', 'nav-badge-opportunities', 'nav-badge-alerts',
  'error-banner', 'toast', 'weights-box', 'btn-calibrate', 'calibrate-hint',
  'cleanup-desc', 'btn-cleanup',
  'kpi-watches', 'kpi-watch-selected', 'kpi-opps', 'kpi-builds',
  'kpi-reviews', 'kpi-cal-method', 'kpi-alerts', 'kpi-alerts-scope',
  'opp-stepper', 'opp-filters', 'tab-opportunities', 'tab-alerts',
  'screen-scout', 'screen-opportunities', 'screen-report', 'screen-portfolio', 'screen-alerts', 'screen-weights',
]) {{
  makeEl(id);
}}

const docListeners = {{}};
globalThis.document = {{
  hidden: false,
  getElementById: (id) => byId[id] || null,
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener: (ev, fn) => {{
    if (!docListeners[ev]) docListeners[ev] = [];
    docListeners[ev].push(fn);
  }},
}};
globalThis.window = {{
  addEventListener: () => {{}},
  GuideDrawer: {{ attach: () => {{}}, isOpen: () => false }},
}};
globalThis.location = {{ hash: '#weights' }};
globalThis.history = {{ replaceState: () => {{}} }};

let bootstrapAlertsTotal = 0;
let bootstrapBuildCount = 0;
const fetchedUrls = [];
globalThis.fetch = async (url) => {{
  fetchedUrls.push(url);
  if (url.includes('/api/dashboard/bootstrap')) {{
    return new Response(JSON.stringify({{
      watches: [{{ slug: 'w1', name: 'W1', active: true, markets: ['vn'], opportunity_count: bootstrapBuildCount, build_count: bootstrapBuildCount }}],
      available_sources: ['app_store'],
      calibration: {{ method: 'default_prior', weights: {{ odi: 0.3, wtp: 0.25, freq: 0.2, trend: 0.15, feasibility: 0.1 }}, sample_count: 0 }},
      calibration_readiness: {{ positive_count: 0, negative_count: 0, total_decisive: 0, min_required: 6, ready: false }},
      alerts_summary: {{ unacknowledged_total: bootstrapAlertsTotal, unacknowledged_by_watch: {{ w1: bootstrapAlertsTotal }}, unacknowledged_global: 0 }},
      finops_status: {{ configured: false }},
      retention_days: 180,
      running_jobs: [],
    }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  if (url.includes('/api/alerts')) {{
    const capped = Array.from({{ length: 100 }}, (_, i) => ({{
      _id: `al-${{i}}`,
      kind: 'opportunity_build',
      watch_slug: 'w1',
      title: `Alert ${{i}}`,
      message: 'msg',
      acknowledged: false,
    }}));
    return new Response(JSON.stringify(capped), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  return new Response('[]', {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
}};

const S = await import({json.dumps(STATE_PATH)});
await import({json.dumps(MAIN_PATH)});
await new Promise((r) => setTimeout(r, 30));

const initialHiddenBadges = {{
  oppHidden: byId['nav-badge-opportunities'].hidden,
  oppText: byId['nav-badge-opportunities'].textContent,
  alertHidden: byId['nav-badge-alerts'].hidden,
  alertText: byId['nav-badge-alerts'].textContent,
}};

// Refresh when 176 unread alerts exist on server
bootstrapAlertsTotal = 176;
bootstrapBuildCount = 2;

const refreshBtn = {{
  disabled: false,
  isConnected: true,
  dataset: {{ action: 'refresh' }},
  setAttribute() {{}},
  removeAttribute() {{}},
  closest(sel) {{ return sel === '[data-action]' ? this : null; }},
}};
for (const fn of docListeners.click || []) {{
  fn({{ target: refreshBtn }});
}}
await new Promise((r) => setTimeout(r, 50));

const afterRefresh = {{
  oppHidden: byId['nav-badge-opportunities'].hidden,
  oppText: byId['nav-badge-opportunities'].textContent,
  alertHidden: byId['nav-badge-alerts'].hidden,
  alertText: byId['nav-badge-alerts'].textContent,
  kpiAlerts: byId['kpi-alerts'].textContent,
  kpiOpps: byId['kpi-opps'].textContent,
}};

// Open Alerts tab (returns 100 items): nav badge & KPI must STAY 176 (never truncate to 100!)
const alertsNavBtn = {{
  dataset: {{ screen: 'alerts' }},
  closest(sel) {{ return sel === '.nav-item[data-screen]' ? this : null; }},
}};
for (const fn of docListeners.click || []) {{
  fn({{ target: alertsNavBtn }});
}}
await new Promise((r) => setTimeout(r, 50));

const afterOpeningAlertsTab = {{
  alertText: byId['nav-badge-alerts'].textContent,
  kpiAlerts: byId['kpi-alerts'].textContent,
  alertsFetchedWith200: fetchedUrls.some((u) => u.includes('/api/alerts?limit=200')),
}};

console.log(JSON.stringify({{ initialHiddenBadges, afterRefresh, afterOpeningAlertsTab }}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["initialHiddenBadges"] == {
        "oppHidden": True,
        "oppText": "",
        "alertHidden": True,
        "alertText": "",
    }
    assert res["afterRefresh"] == {
        "oppHidden": False,
        "oppText": "2",
        "alertHidden": False,
        "alertText": "176",
        "kpiAlerts": "176",
        "kpiOpps": "2",
    }
    assert res["afterOpeningAlertsTab"] == {
        "alertText": "176",
        "kpiAlerts": "176",
        "alertsFetchedWith200": True,
    }

    main_src = (DASHBOARD_DIR / "main.js").read_text(encoding="utf-8")
    assert "focusTrigger: null" in main_src
    assert re.search(
        r"case\s+'drawer-new-experiment':[\s\S]*?closeClusterDetailDrawer\(\);[\s\S]*?openExperimentModal\([\s\S]*?,\s*null\s*\)",
        main_src,
    )



def test_api_timeouts_error_formatting_and_abort_by_key():
    script = f"""
import {{ api, TIMEOUTS }} from {json.dumps(API_PATH)};

const calls = [];
globalThis.fetch = async (url, opts) => {{
  calls.push({{ url, method: opts.method, body: opts.body, aborted: opts.signal.aborted }});
  if (url === '/conflict') {{
    return new Response(JSON.stringify({{ detail: 'Job already running' }}), {{
      status: 409,
      headers: {{ 'content-type': 'application/json' }},
    }});
  }}
  if (url === '/slow') {{
    return new Promise((resolve, reject) => {{
      opts.signal.addEventListener('abort', () => {{
        const err = new Error('aborted');
        err.name = 'AbortError';
        reject(err);
      }});
    }});
  }}
  return new Response(JSON.stringify({{ ok: true }}), {{
    status: 200,
    headers: {{ 'content-type': 'application/json' }},
  }});
}};

let conflictErr = null;
try {{
  await api('/conflict', {{ method: 'POST', body: {{ a: 1 }} }});
}} catch (e) {{
  conflictErr = {{ status: e.status, message: e.message, detail: e.detail }};
}}

const p1 = api('/slow', {{ abortKey: 'watch-load' }}).catch((e) => ({{ isAborted: e.isAborted, name: e.name }}));
const p2 = api('/fast', {{ abortKey: 'watch-load' }});
const [r1, r2] = await Promise.all([p1, p2]);

console.log(JSON.stringify({{ timeouts: TIMEOUTS, conflictErr, superseded: r1, fast: r2 }}));
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["timeouts"] == {
        "READ": 15000,
        "WRITE": 30000,
        "FINOPS": 60000,
        "SCOUT": 120000,
        "DEEP_DIVE": 180000,
    }
    assert res["conflictErr"]["status"] == 409
    assert "409" in res["conflictErr"]["message"]
    assert "Job already running" in res["conflictErr"]["message"]
    assert res["superseded"]["isAborted"] is True
    assert res["fast"] == {"ok": True}


def test_ui_helpers_render_skeleton_with_paired_classes_and_escape_xss():
    res = _run_node(
        """
return {
  skeleton: U.renderSkeleton(2),
  escaped: U.esc('<img src=x onerror=alert(1)>'),
  code: U.codeSpans('Use `<script>` safely'),
  emptyDate: U.fmtDate(null),
  validDate: U.fmtDate('2026-12-20T10:30:00Z'),
};
""",
        module_path=UI_PATH,
        alias="U",
    )
    assert res["skeleton"].count('class="skeleton-card"') == 2
    assert 'class="skeleton skeleton-line' in res["skeleton"]
    assert "<img" not in res["escaped"]
    assert res["code"] == "Use <code>&lt;script&gt;</code> safely"
    assert res["emptyDate"] == "—"
    assert "20/12/2026" in res["validDate"]


def test_alerts_screen_fetches_limit_200_and_optimistically_decrements_summary_on_ack():
    script = f"""
const byId = {{
  'tab-alerts': {{ innerHTML: '', querySelectorAll: () => [] }},
  'toast': {{ textContent: '', style: {{}} }},
}};
globalThis.document = {{
  getElementById: (id) => byId[id] || null,
}};

const fetched = [];
globalThis.fetch = async (url, opts) => {{
  fetched.push({{ url, method: opts?.method || 'GET' }});
  if (url.startsWith('/api/alerts?')) {{
    return new Response(JSON.stringify([
      {{ _id: 'w-a1', kind: 'opportunity_build', watch_slug: 'finance', title: 'T1', message: 'M1', acknowledged: false }},
      {{ _id: 'g-a1', kind: 'quota_warning', watch_slug: null, title: 'T2', message: 'M2', acknowledged: false }},
      {{ _id: 'g-zero', kind: 'quota_warning', watch_slug: null, title: 'T3', message: 'M3', acknowledged: false }},
    ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  if (url.includes('/ack')) {{
    return new Response(JSON.stringify({{ ok: true }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  return new Response('[]', {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
}};

const S = await import({json.dumps(STATE_PATH)});
const A = await import({json.dumps(ALERTS_SCREEN_PATH)});

S.state.selectedSlug = 'finance';
S.state.alertsSummary = {{
  unacknowledged_total: 176,
  unacknowledged_by_watch: {{ finance: 120 }},
  unacknowledged_global: 1,
}};

await A.loadAlertsScreen({{ force: true }});

const snapshotsBeforeCallback = [];
await A.ackAlertAction('w-a1', null, {{
  onAcknowledged: async () => {{
    snapshotsBeforeCallback.push(JSON.parse(JSON.stringify(S.state.alertsSummary)));
  }},
}});

await A.ackAlertAction('g-a1', null, {{
  onAcknowledged: async () => {{
    snapshotsBeforeCallback.push(JSON.parse(JSON.stringify(S.state.alertsSummary)));
  }},
}});

// Clamping at >= 0 when global count is already 0
S.state.alertsSummary.unacknowledged_total = 0;
S.state.alertsSummary.unacknowledged_global = 0;
await A.ackAlertAction('g-zero', null, {{
  onAcknowledged: async () => {{
    snapshotsBeforeCallback.push(JSON.parse(JSON.stringify(S.state.alertsSummary)));
  }},
}});

console.log(JSON.stringify({{
  fetchedUrls: fetched.map((f) => f.url),
  snapshotsBeforeCallback,
}}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert "/api/alerts?limit=200" in res["fetchedUrls"]
    assert res["snapshotsBeforeCallback"][0] == {
        "unacknowledged_total": 175,
        "unacknowledged_by_watch": {"finance": 119},
        "unacknowledged_global": 1,
    }
    assert res["snapshotsBeforeCallback"][1] == {
        "unacknowledged_total": 174,
        "unacknowledged_by_watch": {"finance": 119},
        "unacknowledged_global": 0,
    }
    assert res["snapshotsBeforeCallback"][2] == {
        "unacknowledged_total": 0,
        "unacknowledged_by_watch": {"finance": 119},
        "unacknowledged_global": 0,
    }


def test_jobs_poller_generation_guard_aborts_stale_polls_and_stops_timer_before_callback():
    script = f"""
const byId = {{
  'job-status-pill': {{ hidden: true, innerHTML: '' }},
  'toast': {{ textContent: '', style: {{}} }},
}};
const docListeners = {{}};
globalThis.document = {{
  hidden: false,
  getElementById: (id) => byId[id] || null,
  addEventListener: (ev, fn) => {{ docListeners[ev] = fn; }},
}};

let activeIntervalCb = null;
let clearedCount = 0;
globalThis.setInterval = (fn) => {{
  activeIntervalCb = fn;
  return 101;
}};
globalThis.clearInterval = () => {{
  activeIntervalCb = null;
  clearedCount += 1;
}};

let fetchStep = 0;
let firstResolve = null;
let firstAborted = false;
globalThis.fetch = (url, opts) => {{
  fetchStep += 1;
  if (fetchStep === 1) {{
    return new Promise((resolve, reject) => {{
      firstResolve = resolve;
      opts.signal.addEventListener('abort', () => {{
        firstAborted = true;
        // Resolve even if aborted wouldn't happen in real fetch, so let's also test abort rejection
        const err = new Error('aborted');
        err.name = 'AbortError';
        reject(err);
      }});
    }});
  }}
  if (fetchStep === 2) {{
    // Stale response that ignores abort and resolves AFTER updateRunningJobs bumped generation
    return new Promise((resolve) => {{
      firstResolve = () => resolve(new Response(JSON.stringify([
        {{ job: 'collect', watch_slug: 'w1', status: 'done' }},
      ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }}));
    }});
  }}
  return Promise.resolve(new Response(JSON.stringify([
    {{ job: 'analyze', watch_slug: 'w2', status: 'done' }},
  ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }}));
}};

const S = await import({json.dumps(STATE_PATH)});
const P = await import({json.dumps(JOBS_POLLER_PATH)});

let callbackInvocations = 0;
let timerClearedBeforeCallback = null;
const onFinished = async (finished) => {{
  callbackInvocations += 1;
  timerClearedBeforeCallback = activeIntervalCb === null;
  return finished;
}};

// 1. Start running job & trigger poll #1, then updateRunningJobs must abort in-flight poll #1
P.updateRunningJobs([{{ job: 'collect', watch_slug: 'w1', status: 'running', started_at: new Date().toISOString() }}]);
P.syncJobPoller({{ onJobFinished: onFinished }});
activeIntervalCb();
P.updateRunningJobs([{{ job: 'collect', watch_slug: 'w1', status: 'running', started_at: new Date().toISOString() }}]);
await new Promise((r) => setTimeout(r, 10));

// 2. Trigger poll #2, bump generation via updateRunningJobs BEFORE poll #2 resolves -> stale response must be ignored
activeIntervalCb();
P.updateRunningJobs([{{ job: 'analyze', watch_slug: 'w2', status: 'running', started_at: new Date().toISOString() }}]);
firstResolve();
await new Promise((r) => setTimeout(r, 10));
const afterStaleResolve = {{
  callbackInvocations,
  runningJobs: S.state.runningJobs.map((j) => `${{j.job}}:${{j.watch_slug}}`),
}};

// 3. Trigger poll #3 where job finishes -> stopJobPoller MUST execute BEFORE awaiting onFinishedCallback
activeIntervalCb();
await new Promise((r) => setTimeout(r, 20));

console.log(JSON.stringify({{
  firstAborted,
  afterStaleResolve,
  callbackInvocations,
  timerClearedBeforeCallback,
  clearedCountPositive: clearedCount > 0,
}}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["firstAborted"] is True
    assert res["afterStaleResolve"] == {
        "callbackInvocations": 0,
        "runningJobs": ["analyze:w2"],
    }
    assert res["callbackInvocations"] == 1
    assert res["timerClearedBeforeCallback"] is True
    assert res["clearedCountPositive"] is True


def test_modals_shared_deep_dive_lock_custom_clear_and_cluster_select_seq_guard():
    script = f"""
const makeClassList = () => {{
  const set = new Set();
  return {{
    add: (...c) => c.forEach((x) => set.add(x)),
    remove: (...c) => c.forEach((x) => set.delete(x)),
    contains: (c) => set.has(c),
  }};
}};
const byId = {{}};
const makeEl = (id) => {{
  const listeners = {{}};
  const el = {{
    id,
    value: '',
    textContent: '',
    innerHTML: '',
    hidden: false,
    disabled: false,
    readOnly: false,
    isConnected: true,
    style: {{}},
    classList: makeClassList(),
    setAttribute() {{}},
    removeAttribute() {{}},
    hasAttribute() {{ return false; }},
    getAttribute() {{ return null; }},
    querySelector() {{ return null; }},
    querySelectorAll() {{ return []; }},
    getClientRects() {{ return [{{ width: 10, height: 10 }}]; }},
    focus() {{}},
    addEventListener(ev, fn) {{ listeners[ev] = fn; }},
    dispatch(ev) {{ if (listeners[ev]) listeners[ev]({{ target: el }}); }},
  }};
  byId[id] = el;
  return el;
}};

for (const id of [
  'deep-dive-modal', 'dd-title', 'dd-meta', 'dd-citation-banner', 'dd-prose', 'dd-raw', 'dd-toggle-btn',
  'experiment-modal', 'experiment-modal-title', 'ex-id', 'ex-app-id', 'ex-segment', 'ex-market',
  'ex-window-days', 'ex-visitors', 'ex-clicks', 'ex-intent', 'ex-orders', 'ex-revenue',
  'ex-watch-select', 'ex-watch-custom', 'ex-cluster-select', 'ex-cluster-custom',
  'pm-watch-select', 'pm-watch-custom', 'pm-cluster-select', 'pm-cluster-custom',
  'toast',
]) {{
  makeEl(id);
}}

globalThis.document = {{
  activeElement: null,
  getElementById: (id) => byId[id] || null,
  querySelectorAll: () => [],
  addEventListener: () => {{}},
}};
globalThis.window = {{ GuideDrawer: {{ isOpen: () => false }} }};

const deepDiveResolvers = [];
let deepDiveFetchCount = 0;
let releaseWatchA = null;
globalThis.fetch = (url) => {{
  if (url.includes('/deep-dive')) {{
    deepDiveFetchCount += 1;
    return new Promise((resolve) => {{
      deepDiveResolvers.push(() => resolve(new Response(JSON.stringify({{
        cluster_title: 'First Cluster',
        mode: 'deterministic',
        score: 80,
        verdict: 'BUILD',
        markdown: '# First',
        html: '<h1>First</h1>',
        citation_audit: {{ passed: true, verified_count: 1, dropped_count: 0, dropped_reasons: [] }},
      }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }})));
    }});
  }}
  if (url.includes('/api/watches/watch-a/opportunities')) {{
    return new Promise((resolve) => {{
      releaseWatchA = () => resolve(new Response(JSON.stringify([
        {{ cluster_slug: 'stale-a', title: 'Stale A', latest_score: 70 }},
      ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }}));
    }});
  }}
  if (url.includes('/api/watches/watch-b/opportunities')) {{
    return Promise.resolve(new Response(JSON.stringify([
      {{ cluster_slug: 'fresh-b', title: 'Fresh B', latest_score: 88 }},
    ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }}));
  }}
  return Promise.resolve(new Response('[]', {{ status: 200, headers: {{ 'content-type': 'application/json' }} }}));
}};

const S = await import({json.dumps(STATE_PATH)});
const M = await import({json.dumps(MODALS_PATH)});
M.initModalBindings();

// 1. Shared busy key 'deep-dive' blocks concurrent deep-dive for a DIFFERENT cluster
S.state.selectedSlug = 'watch-a';
const p1 = M.openDeepDiveModal('cluster-1', makeEl('btn-1'));
const p2 = M.openDeepDiveModal('cluster-2', makeEl('btn-2'));
const secondSettledImmediately = await Promise.race([
  p2.then((v) => ({{ settled: true, val: v }})),
  new Promise((r) => setTimeout(() => r({{ settled: false }}), 20)),
]);
const secondBlocked = secondSettledImmediately.settled && secondSettledImmediately.val === undefined;
for (const release of deepDiveResolvers) release();
await Promise.all([p1, p2]);

// 2. Empty watches / empty clusters fallback clears stale custom inputs when desired is empty
S.state.watches = [];
S.state.selectedSlug = null;
byId['ex-watch-custom'].value = 'stale-watch';
byId['ex-cluster-custom'].value = 'stale-cluster';
await M.openExperimentModal(null, null);
const clearedCustomValues = {{
  watchCustom: byId['ex-watch-custom'].value,
  clusterCustom: byId['ex-cluster-custom'].value,
  watchSelect: byId['ex-watch-select'].value,
  clusterSelect: byId['ex-cluster-select'].value,
}};

// 3. Sequence guard drops slow watch-a response after fast switch to watch-b
S.state.watches = [
  {{ slug: 'watch-a', name: 'Watch A' }},
  {{ slug: 'watch-b', name: 'Watch B' }},
];
S.state.selectedSlug = 'watch-a';
S.state.opportunitiesByWatch = {{}};
const openPromise = M.openExperimentModal(null, null);
await new Promise((r) => setTimeout(r, 10));
// Rapidly switch watch dropdown to watch-b while watch-a fetch is still pending
byId['ex-watch-select'].value = 'watch-b';
byId['ex-watch-select'].dispatch('change');
await new Promise((r) => setTimeout(r, 10));
// Now slow watch-a resolves AFTER watch-b has already populated #ex-cluster-select
releaseWatchA();
await openPromise;
await new Promise((r) => setTimeout(r, 10));

const finalClusterAfterRace = {{
  clusterValue: byId['ex-cluster-select'].value,
  clusterHasFreshB: byId['ex-cluster-select'].innerHTML.includes('fresh-b'),
  clusterHasStaleA: byId['ex-cluster-select'].innerHTML.includes('stale-a'),
}};

console.log(JSON.stringify({{
  deepDiveFetchCount,
  secondBlocked,
  clearedCustomValues,
  finalClusterAfterRace,
}}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    assert res["deepDiveFetchCount"] == 1
    assert res["secondBlocked"] is True
    assert res["clearedCustomValues"] == {
        "watchCustom": "",
        "clusterCustom": "",
        "watchSelect": "__custom__",
        "clusterSelect": "__custom__",
    }
    assert res["finalClusterAfterRace"] == {
        "clusterValue": "fresh-b",
        "clusterHasFreshB": True,
        "clusterHasStaleA": False,
    }


def test_report_prose_h2_scroll_margin_and_modal_custom_input_aria_labels():
    css = (DASHBOARD_DIR / "dashboard.css").read_text(encoding="utf-8")
    assert re.search(
        r"\.prose\s+h2\s*\{[^}]*scroll-margin-top\s*:\s*calc\(\s*var\(--topbar-height\)\s*\+\s*var\(--space-4\)\s*\)",
        css,
    ), "dashboard.css must set .prose h2 scroll-margin-top using --topbar-height + --space-4 tokens"

    html = DASHBOARD_HTML_PATH.read_text(encoding="utf-8")
    for custom_id in (
        "ex-watch-custom",
        "ex-cluster-custom",
        "pm-watch-custom",
        "pm-cluster-custom",
    ):
        match = re.search(rf'<input[^>]*\bid="{custom_id}"[^>]*>', html)
        assert match is not None, f"Missing #{custom_id} in dashboard.html"
        assert re.search(r'\baria-label="[^"]+"', match.group(0)), (
            f"#{custom_id} must declare a non-empty aria-label"
        )


def test_detail_drawer_collapses_older_weekly_metrics_and_shows_legacy_quote_hint():
    script = f"""
const makeClassList = (initial = []) => {{
  const set = new Set(initial);
  return {{
    add: (...c) => c.forEach((x) => set.add(x)),
    remove: (...c) => c.forEach((x) => set.delete(x)),
    contains: (c) => set.has(c),
  }};
}};
const created = [];
const makeEl = (tag) => {{
  const el = {{
    tagName: tag.toUpperCase(),
    id: '',
    className: '',
    classList: makeClassList(),
    hidden: false,
    isConnected: true,
    textContent: '',
    innerHTML: '',
    children: [],
    append(...nodes) {{ this.children.push(...nodes); }},
    setAttribute() {{}},
    addEventListener() {{}},
    querySelectorAll() {{ return []; }},
    focus() {{}},
  }};
  created.push(el);
  return el;
}};

const docEl = makeEl('html');
const body = makeEl('body');
globalThis.document = {{
  documentElement: docEl,
  body,
  activeElement: null,
  createElement: (tag) => makeEl(tag),
  getElementById: () => null,
  addEventListener: () => {{}},
  querySelector: () => null,
  querySelectorAll: () => [],
}};
globalThis.window = {{ GuideDrawer: {{ isOpen: () => false }} }};

const twelveWeeks = Array.from({{ length: 12 }}, (_, i) => ({{
  week: `2026-W${{String(i + 1).padStart(2, '0')}}`,
  mentions: i + 2,
  unique_authors: i + 1,
  score: 50 + i,
}}));
const sixWeeks = twelveWeeks.slice(0, 6);

globalThis.fetch = async (url) => {{
  if (url.includes('/clusters/many-weeks')) {{
    return new Response(JSON.stringify({{
      cluster: {{
        cluster_slug: 'many-weeks',
        title: 'Many Weeks Cluster',
        description: 'Recurring sync pain',
        latest_score: 76.5,
        latest_verdict: 'BUILD',
        trend_status: 'rising',
        weeks_active: 12,
        growth_pct: 32,
        unique_authors: 45,
        total_mentions: 88,
        platforms: ['app_store'],
        markets: ['vn'],
        feature_snapshot: {{ odi: 0.8, wtp: 0.7, freq: 0.65, trend: 0.75, feasibility: 0.85 }},
        evidence_quotes: [],
        top_terms: ['sao lưu', 'đồng bộ'],
      }},
      weekly_metrics: twelveWeeks,
    }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
  }}
  return new Response(JSON.stringify({{
    cluster: {{
      cluster_slug: 'few-weeks',
      title: 'Few Weeks Cluster',
      latest_score: 62,
      latest_verdict: 'REVIEW',
      evidence_quotes: [{{ quote: 'Real quote', platform: 'app_store' }}],
    }},
    weekly_metrics: sixWeeks,
  }}), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
}};

const D = await import({json.dumps(DETAIL_DRAWER_PATH)});
await D.openClusterDetailDrawer('finance', 'many-weeks', null);
const detailBody = created.find((el) => el.className === 'detail-body');
const htmlMany = detailBody.innerHTML;

await D.openClusterDetailDrawer('finance', 'few-weeks', null);
const htmlFew = detailBody.innerHTML;

console.log(JSON.stringify({{ htmlMany, htmlFew }}));
process.exit(0);
"""
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = json.loads(out)
    html_many = res["htmlMany"]
    html_few = res["htmlFew"]

    # Full 12-week sparkline points
    assert html_many.count("<circle ") == 12

    # Collapsible older-weeks details element with exact count (12 - 8 = 4)
    assert '<details class="weekly-more">' in html_many
    assert "<summary>Xem thêm 4 tuần trước đó</summary>" in html_many

    before_details, after_details = html_many.split('<details class="weekly-more">', 1)
    assert "<code>2026-W12</code>" in before_details
    assert "<code>2026-W05</code>" in before_details
    assert "<code>2026-W04</code>" not in before_details
    assert "<code>2026-W04</code>" in after_details
    assert "<code>2026-W01</code>" in after_details

    # 6-week cluster has no collapsible details
    assert '<details class="weekly-more">' not in html_few
    assert "2026-W06" in html_few
    assert "2026-W01" in html_few

    # Legacy 0-quote helpful hint
    assert (
        "Cụm này được phân tích trước bản cập nhật lưu trích dẫn — bấm Phân tích lại hoặc Deep-Dive để xem đầy đủ trích dẫn."
        in html_many
    )

    # Above-the-fold section ordering
    idx_weekly = html_many.index("Xu hướng theo tuần")
    idx_scores = html_many.index("5 trục chấm điểm thành phần")
    idx_quotes = html_many.index("Trích dẫn nguyên văn")
    idx_terms = html_many.index("Từ khóa nổi bật")
    assert idx_weekly < idx_scores < idx_quotes < idx_terms


def test_dashboard_css_polish_rules_jobs_poller_sentinel_and_alerts_quota_unit():
    css = (DASHBOARD_DIR / "dashboard.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
    assert re.search(
        r"td\s+\.pill\s*,\s*\.meta-row\s+\.pill\s*\{[^}]*white-space\s*:\s*nowrap",
        css,
    )
    assert re.search(
        r"\.detail-body:focus\s*,\s*\.guide-body:focus\s*\{[^}]*outline\s*:\s*none",
        css,
    )
    assert re.search(r"\.weekly-more\s*\{[^}]*margin-top\s*:\s*8px", css)
    assert re.search(
        r"\.weekly-more\s+summary\s*\{[^}]*color\s*:\s*var\(--accent-ink\)",
        css,
    )

    # Verify jobs-poller does NOT collide activePollGen with initial pollGeneration === 0
    poller_script = f"""
const byId = {{
  'job-status-pill': {{ hidden: true, innerHTML: '' }},
  'toast': {{ textContent: '', style: {{}} }},
}};
globalThis.document = {{
  hidden: false,
  getElementById: (id) => byId[id] || null,
  addEventListener: () => {{}},
}};
let tickCb = null;
globalThis.setInterval = (fn) => {{ tickCb = fn; return 1; }};
globalThis.clearInterval = () => {{ tickCb = null; }};

let pollFetches = 0;
globalThis.fetch = async () => {{
  pollFetches += 1;
  return new Response(JSON.stringify([
    {{ job: 'collect', watch_slug: 'w0', status: 'running', started_at: new Date().toISOString() }},
  ]), {{ status: 200, headers: {{ 'content-type': 'application/json' }} }});
}};

const S = await import({json.dumps(STATE_PATH)});
const P = await import({json.dumps(JOBS_POLLER_PATH)});

// Populate state.runningJobs directly without calling updateRunningJobs (pollGeneration stays 0)
S.state.runningJobs = [{{ job: 'collect', watch_slug: 'w0', status: 'running', started_at: new Date().toISOString() }}];
P.syncJobPoller();
tickCb();
await new Promise((r) => setTimeout(r, 20));
console.log(JSON.stringify({{ pollFetches }}));
process.exit(0);
"""
    poller_out = subprocess.run(
        ["node", "--input-type=module", "-e", poller_script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert json.loads(poller_out) == {"pollFetches": 1}

    # Verify alerts screen displays connector-supplied limit & unit from /api/quota
    alerts_script = f"""
const byId = {{ 'tab-alerts': {{ innerHTML: '', querySelectorAll: () => [] }} }};
globalThis.document = {{ getElementById: (id) => byId[id] || null }};
const S = await import({json.dumps(STATE_PATH)});
const A = await import({json.dumps(ALERTS_SCREEN_PATH)});
S.state.alerts = [];
S.state.quotas = [
  {{ connector: 'x_api', period: '2026-12', units_used: 160, calls: 4, limit: 1600, unit: 'post_read', exhausted: false }},
  {{ connector: 'apify', period: '2026-12', units_used: 20, calls: 20, limit: 25, unit: 'actor_run', exhausted: false }},
];
A.renderAlertsScreen();
console.log(JSON.stringify({{ html: byId['tab-alerts'].innerHTML }}));
"""
    alerts_out = subprocess.run(
        ["node", "--input-type=module", "-e", alerts_script],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    alerts_html = json.loads(alerts_out)["html"]
    assert "160 / 1600 post_read (10%)" in alerts_html
    assert "20 / 25 actor_run (80%)" in alerts_html


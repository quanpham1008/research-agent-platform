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


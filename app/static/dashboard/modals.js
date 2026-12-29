/* 5 accessible modals: Watch (Create/Edit), Deep-Dive (HTML+MD), Experiment, Postmortem, Manual FinOps. */

import { api, TIMEOUTS } from './api.js';
import { state, nextSeq, isCurrentSeq } from './state.js';
import { slugify } from './logic.js';
import { esc, openModal, closeModal, withBusy, toast } from './ui.js';

const FALLBACK_SOURCES = [
  'app_store',
  'google_play',
  'youtube',
  'web',
  'v2ex',
  'hackernews',
  'github',
  'rss',
];

let watchModalMode = 'create';
let watchEditSlug = null;
let slugManuallyEdited = false;
let currentDeepDiveMd = '';
let deepDiveShowRaw = false;
let bindingsInitialized = false;

function $(id) {
  return document.getElementById(id);
}

function splitCsv(val) {
  return String(val || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

function parseIntVal(id, fallback = 0) {
  const raw = $(id)?.value;
  const n = Number.parseInt(String(raw ?? ''), 10);
  return Number.isFinite(n) ? Math.max(0, n) : fallback;
}

function parseFloatVal(id, fallback = 0) {
  const raw = $(id)?.value;
  const n = Number.parseFloat(String(raw ?? ''));
  return Number.isFinite(n) ? Math.max(0, n) : fallback;
}

function parseSeedApps(raw) {
  const lines = String(raw || '')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
  const out = [];
  for (const line of lines) {
    const parts = line.split(':').map((s) => s.trim());
    if (parts.length < 2) continue;
    const store = parts[0] === 'google_play' ? 'google_play' : parts[0] === 'app_store' ? 'app_store' : null;
    if (!store || !parts[1]) continue;
    out.push({
      store,
      app_id: parts[1],
      country: parts[2] || 'us',
    });
  }
  return out;
}

function formatSeedApps(seedApps) {
  if (!Array.isArray(seedApps) || !seedApps.length) return '';
  return seedApps
    .map((a) => `${a.store}:${a.app_id}:${a.country || 'us'}`)
    .join('\n');
}

function renderWatchSourceCheckboxes(selectedSources = []) {
  const box = $('nw-sources');
  if (!box) return;
  const available =
    Array.isArray(state.availableSources) && state.availableSources.length
      ? state.availableSources
      : FALLBACK_SOURCES;
  const allSources = [...new Set([...available, ...(selectedSources || [])])];
  const selectedSet = new Set(selectedSources || []);
  box.innerHTML = allSources
    .map(
      (src) => `
      <label class="checkbox-item">
        <input type="checkbox" name="nw-source" value="${esc(src)}" ${selectedSet.has(src) ? 'checked' : ''} />
        <code>${esc(src)}</code>
      </label>
    `
    )
    .join('');
}

function setMarketCheckboxes(markets) {
  const set = new Set(
    Array.isArray(markets) && markets.length ? markets : ['vn', 'us']
  );
  document.querySelectorAll('input[name="nw-market"]').forEach((cb) => {
    cb.checked = set.has(cb.value);
  });
}

function readCheckedValues(name) {
  return [...document.querySelectorAll(`input[name="${name}"]:checked`)].map(
    (cb) => cb.value
  );
}

export function openWatchModal(watchOrPrefill = null, triggerEl = null) {
  const isEdit = Boolean(watchOrPrefill && watchOrPrefill._mode === 'edit');
  watchModalMode = isEdit ? 'edit' : 'create';
  watchEditSlug = isEdit ? watchOrPrefill.slug : null;
  slugManuallyEdited = Boolean(watchOrPrefill && watchOrPrefill.slug);

  const titleEl = $('watch-modal-title');
  const submitBtn = $('watch-submit-btn');
  const slugInput = $('nw-slug');

  if (titleEl) {
    titleEl.textContent = isEdit
      ? `Chỉnh sửa Watch: ${watchOrPrefill.slug}`
      : 'Tạo Watch mới';
  }
  if (submitBtn) {
    submitBtn.textContent = isEdit ? 'Lưu thay đổi' : 'Tạo Watch';
  }

  const w = watchOrPrefill || {};
  const kw = w.keywords || {};
  if ($('nw-name')) $('nw-name').value = w.name || '';
  if (slugInput) {
    slugInput.value = w.slug || '';
    slugInput.readOnly = isEdit;
    slugInput.disabled = isEdit;
  }
  if ($('nw-desc')) $('nw-desc').value = w.description || '';
  if ($('nw-vi')) $('nw-vi').value = Array.isArray(kw.vi) ? kw.vi.join(', ') : '';
  if ($('nw-en')) $('nw-en').value = Array.isArray(kw.en) ? kw.en.join(', ') : '';
  if ($('nw-zh')) $('nw-zh').value = Array.isArray(kw.zh) ? kw.zh.join(', ') : '';
  if ($('nw-seed-apps')) $('nw-seed-apps').value = formatSeedApps(w.seed_apps);
  if ($('nw-rss')) $('nw-rss').value = Array.isArray(w.rss_feeds) ? w.rss_feeds.join('\n') : '';

  const defaultMarkets =
    Array.isArray(w.markets) && w.markets.length
      ? w.markets
      : [
          ...(Array.isArray(kw.vi) && kw.vi.length ? ['vn'] : []),
          ...(Array.isArray(kw.en) && kw.en.length ? ['us'] : []),
          ...(Array.isArray(kw.zh) && kw.zh.length ? ['cn'] : []),
        ];
  setMarketCheckboxes(defaultMarkets.length ? defaultMarkets : ['vn', 'us']);
  renderWatchSourceCheckboxes(isEdit ? w.sources || [] : w.sources || []);

  openModal('watch-modal', triggerEl);
}

export async function submitWatchForm(btn, { onSaved } = {}) {
  const slug = ($('nw-slug')?.value || '').trim();
  const name = ($('nw-name')?.value || '').trim();
  if (!slug || !name) {
    toast('Cần nhập tên ngách và slug định danh');
    return;
  }
  const markets = readCheckedValues('nw-market');
  if (!markets.length) {
    toast('Cần chọn ít nhất 1 thị trường (VN / US / CN)');
    return;
  }
  const sources = readCheckedValues('nw-source');
  const keywords = {
    vi: splitCsv($('nw-vi')?.value),
    en: splitCsv($('nw-en')?.value),
    zh: splitCsv($('nw-zh')?.value),
  };
  const seed_apps = parseSeedApps($('nw-seed-apps')?.value);
  const rss_feeds = String($('nw-rss')?.value || '')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
  const description = ($('nw-desc')?.value || '').trim();

  const isEdit = watchModalMode === 'edit' && watchEditSlug;
  return withBusy('watch-submit', btn, async () => {
    try {
      if (isEdit) {
        const body = {
          name,
          description,
          markets,
          keywords,
          seed_apps,
          rss_feeds,
        };
        if (sources.length) body.sources = sources;
        await api(`/api/watches/${encodeURIComponent(watchEditSlug)}`, {
          method: 'PATCH',
          timeoutMs: TIMEOUTS.WRITE,
          body,
        });
        closeModal('watch-modal');
        toast(`Đã cập nhật Watch ${watchEditSlug}`);
        if (typeof onSaved === 'function') await onSaved(watchEditSlug, 'edit');
      } else {
        const body = {
          slug,
          name,
          description,
          markets,
          keywords,
          seed_apps,
          rss_feeds,
          sources: sources.length ? sources : null,
        };
        await api('/api/watches', {
          method: 'POST',
          timeoutMs: TIMEOUTS.WRITE,
          body,
        });
        closeModal('watch-modal');
        toast(`Đã tạo Watch ${slug} (từ khóa đang được mở rộng nền)`);
        if (typeof onSaved === 'function') await onSaved(slug, 'create');
      }
    } catch (err) {
      toast(`Lỗi lưu Watch: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

/* --- Deep-Dive Modal --- */

function syncDeepDiveView() {
  const prose = $('dd-prose');
  const raw = $('dd-raw');
  const toggleBtn = $('dd-toggle-btn');
  if (prose) prose.hidden = deepDiveShowRaw;
  if (raw) raw.hidden = !deepDiveShowRaw;
  if (toggleBtn) {
    toggleBtn.textContent = deepDiveShowRaw ? 'Xem bản đọc HTML' : 'Xem Markdown gốc';
  }
}

export function toggleDeepDiveRaw() {
  deepDiveShowRaw = !deepDiveShowRaw;
  syncDeepDiveView();
}

export async function copyDeepDiveMarkdown() {
  if (!currentDeepDiveMd) {
    toast('Chưa có nội dung Markdown để sao chép');
    return;
  }
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(currentDeepDiveMd);
      toast('Đã sao chép Markdown vào clipboard');
    } else {
      toast('Trình duyệt không hỗ trợ clipboard tự động');
    }
  } catch (err) {
    toast(`Không sao chép được: ${err && err.message ? err.message : String(err)}`);
  }
}

export async function openDeepDiveModal(
  clusterSlug,
  btn,
  { onBeforeOpen, focusTrigger } = {}
) {
  if (!state.selectedSlug || !clusterSlug) return false;
  return withBusy('deep-dive', btn, async () => {
    toast('Đang chạy Deep-Dive & kiểm trích dẫn (có thể mất tới 1–3 phút)...');
    try {
      const res = await api(
        `/api/watches/${encodeURIComponent(state.selectedSlug)}/deep-dive`,
        {
          method: 'POST',
          timeoutMs: TIMEOUTS.DEEP_DIVE,
          body: { cluster_slug: clusterSlug, use_llm: true, run_trends: false },
        }
      );
      currentDeepDiveMd = res.markdown || '';
      deepDiveShowRaw = false;

      if ($('dd-title')) {
        $('dd-title').textContent = `Deep-Dive: ${res.cluster_title || clusterSlug}`;
      }
      if ($('dd-meta')) {
        $('dd-meta').innerHTML = `
          <span class="pill info">${esc(res.mode || 'deterministic')}</span>
          <span>Điểm: <b class="num">${esc(res.score)}/100</b></span>
          <span class="pill ${esc((res.verdict || '').toLowerCase())}">${esc(res.verdict || '')}</span>
        `;
      }
      const audit = res.citation_audit || {};
      const banner = $('dd-citation-banner');
      if (banner) {
        const verified = Number(audit.verified_count || 0);
        const dropped = Number(audit.dropped_count || 0);
        const reasons = Array.isArray(audit.dropped_reasons) ? audit.dropped_reasons : [];
        banner.hidden = false;
        banner.innerHTML = `
          <span class="pill ${audit.passed ? 'ok' : 'warn'}">${audit.passed ? 'Trích dẫn đạt chuẩn' : 'Cần kiểm tra trích dẫn'}</span>
          <span>Đã xác thực: <b class="num">${verified}</b> · Đã loại bỏ: <b class="num">${dropped}</b></span>
          ${reasons.length ? `<span class="muted">Lý do loại: ${esc(reasons.join('; '))}</span>` : ''}
        `;
      }
      if ($('dd-prose')) {
        // Server-sanitized HTML rendered via app.guides.render_untrusted_html
        $('dd-prose').innerHTML = res.html || `<pre class="md">${esc(currentDeepDiveMd)}</pre>`;
      }
      if ($('dd-raw')) {
        $('dd-raw').textContent = currentDeepDiveMd;
      }
      syncDeepDiveView();
      if (typeof onBeforeOpen === 'function') onBeforeOpen();
      const modalTrigger =
        focusTrigger !== undefined ? focusTrigger : onBeforeOpen ? null : btn;
      openModal('deep-dive-modal', modalTrigger);
      return true;
    } catch (err) {
      toast(`Lỗi Deep-Dive: ${err && err.message ? err.message : String(err)}`);
      return false;
    }
  });
}

/* --- Watch & Cluster Dynamic Dropdowns (shared by Experiment & Postmortem modals) --- */

function syncCustomInput(selectEl, customInput) {
  if (!selectEl || !customInput) return;
  const isCustom = selectEl.value === '__custom__';
  customInput.hidden = !isCustom;
}

function populateWatchSelect(selectEl, customInput, desiredWatch = '') {
  if (!selectEl) return;
  const watches = state.watches || [];
  const hasDesired = desiredWatch && watches.some((w) => w.slug === desiredWatch);
  const opts = watches.map(
    (w) => `<option value="${esc(w.slug)}">${esc(w.slug)} — ${esc(w.name)}</option>`
  );
  opts.push('<option value="__custom__">Nhập thủ công...</option>');
  selectEl.innerHTML = opts.join('');

  if (hasDesired) {
    selectEl.value = desiredWatch;
    if (customInput) customInput.value = '';
  } else if (desiredWatch) {
    selectEl.value = '__custom__';
    if (customInput) customInput.value = desiredWatch;
  } else if (watches.length) {
    selectEl.value = state.selectedSlug || watches[0].slug;
    if (customInput) customInput.value = '';
  } else {
    selectEl.value = '__custom__';
    if (customInput) customInput.value = '';
  }
  syncCustomInput(selectEl, customInput);
}

async function ensureWatchClusters(watchSlug) {
  if (!watchSlug || watchSlug === '__custom__') return [];
  if (Array.isArray(state.opportunitiesByWatch[watchSlug])) {
    return state.opportunitiesByWatch[watchSlug];
  }
  try {
    const opps = await api(
      `/api/watches/${encodeURIComponent(watchSlug)}/opportunities?limit=50`,
      { timeoutMs: TIMEOUTS.READ }
    );
    state.opportunitiesByWatch[watchSlug] = Array.isArray(opps) ? opps : [];
    return state.opportunitiesByWatch[watchSlug];
  } catch {
    return [];
  }
}

async function populateClusterSelect(watchSelect, clusterSelect, customInput, desiredCluster = '') {
  if (!clusterSelect) return;
  const seq = nextSeq('modal-cluster-select');
  const watchSlug = watchSelect ? watchSelect.value : '';
  const clusters = await ensureWatchClusters(watchSlug);
  if (!isCurrentSeq('modal-cluster-select', seq)) return;
  const opts = clusters.map(
    (c) =>
      `<option value="${esc(c.cluster_slug)}">${esc(c.cluster_slug)} — ${esc(c.title)} (${Number(c.latest_score || 0).toFixed(0)})</option>`
  );
  opts.push('<option value="__custom__">Nhập thủ công...</option>');
  clusterSelect.innerHTML = opts.join('');

  const hasDesired = desiredCluster && clusters.some((c) => c.cluster_slug === desiredCluster);
  if (hasDesired) {
    clusterSelect.value = desiredCluster;
    if (customInput) customInput.value = '';
  } else if (desiredCluster) {
    clusterSelect.value = '__custom__';
    if (customInput) customInput.value = desiredCluster;
  } else if (clusters.length) {
    clusterSelect.value = clusters[0].cluster_slug;
    if (customInput) customInput.value = '';
  } else {
    clusterSelect.value = '__custom__';
    if (customInput) customInput.value = '';
  }
  syncCustomInput(clusterSelect, customInput);
}

function readSelectOrCustom(selectId, customId) {
  const sel = $(selectId);
  const custom = $(customId);
  if (!sel) return '';
  if (sel.value === '__custom__') return (custom?.value || '').trim();
  return (sel.value || '').trim();
}

function populateAppAndExpDatalists() {
  const appIds = new Set();
  const expIds = new Set();
  for (const e of state.experiments || []) {
    if (e.app_id) appIds.add(e.app_id);
    if (e.experiment_id) expIds.add(e.experiment_id);
  }
  for (const s of state.finops?.snapshots || []) {
    if (s.app_id) appIds.add(s.app_id);
  }
  const appList = $('pm-app-list');
  if (appList) {
    appList.innerHTML = [...appIds].map((id) => `<option value="${esc(id)}"></option>`).join('');
  }
  const expList = $('pm-exp-list');
  if (expList) {
    expList.innerHTML = [...expIds].map((id) => `<option value="${esc(id)}"></option>`).join('');
  }
}

/* --- Experiment Modal --- */

export async function openExperimentModal(expOrPrefill = null, triggerEl = null) {
  const e = expOrPrefill || {};
  const isEdit = Boolean(e.experiment_id && e._mode === 'edit');
  if ($('experiment-modal-title')) {
    $('experiment-modal-title').textContent = isEdit
      ? `Cập nhật số liệu: ${e.experiment_id}`
      : 'Tạo / cập nhật thí nghiệm kiểm chứng 14 ngày';
  }

  const now = new Date();
  const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
  const suggestedCluster = e.cluster_slug ? slugify(e.cluster_slug).slice(0, 24) : '';
  const defaultExpId = e.experiment_id || (suggestedCluster ? `exp-${suggestedCluster}-${ym}` : '');
  const defaultAppId = e.app_id || suggestedCluster || '';

  if ($('ex-id')) {
    $('ex-id').value = defaultExpId;
    $('ex-id').readOnly = isEdit;
    $('ex-id').disabled = isEdit;
  }
  if ($('ex-app-id')) $('ex-app-id').value = defaultAppId;
  if ($('ex-segment')) $('ex-segment').value = e.segment || 'b2c';
  if ($('ex-market')) $('ex-market').value = e.market || 'vn';
  if ($('ex-window-days')) $('ex-window-days').value = String(e.window_days ?? 14);
  if ($('ex-visitors')) $('ex-visitors').value = String(e.unique_visitors ?? 0);
  if ($('ex-clicks')) $('ex-clicks').value = String(e.cta_clicks ?? 0);
  if ($('ex-intent')) $('ex-intent').value = String(e.intent_conversions ?? 0);
  if ($('ex-orders')) $('ex-orders').value = String(e.paid_orders ?? 0);
  if ($('ex-revenue')) $('ex-revenue').value = String(e.revenue_usd ?? 0);

  const desiredWatch = e.watch_slug || state.selectedSlug || '';
  populateWatchSelect($('ex-watch-select'), $('ex-watch-custom'), desiredWatch);
  openModal('experiment-modal', triggerEl);
  await populateClusterSelect(
    $('ex-watch-select'),
    $('ex-cluster-select'),
    $('ex-cluster-custom'),
    e.cluster_slug || ''
  );
}

export async function submitExperimentForm(btn, { onSaved } = {}) {
  const payload = {
    experiment_id: ($('ex-id')?.value || '').trim(),
    app_id: ($('ex-app-id')?.value || '').trim(),
    watch_slug: readSelectOrCustom('ex-watch-select', 'ex-watch-custom'),
    cluster_slug: readSelectOrCustom('ex-cluster-select', 'ex-cluster-custom'),
    segment: $('ex-segment')?.value || 'b2c',
    market: $('ex-market')?.value || 'vn',
    window_days: Math.max(1, Math.min(90, parseIntVal('ex-window-days', 14))),
    unique_visitors: parseIntVal('ex-visitors', 0),
    cta_clicks: parseIntVal('ex-clicks', 0),
    intent_conversions: parseIntVal('ex-intent', 0),
    paid_orders: parseIntVal('ex-orders', 0),
    revenue_usd: parseFloatVal('ex-revenue', 0),
  };
  if (!payload.experiment_id || !payload.app_id) {
    toast('Cần nhập Mã thí nghiệm và Mã ứng dụng (App ID)');
    return;
  }
  if (!payload.watch_slug || !payload.cluster_slug) {
    toast('Cần chọn hoặc nhập Watch và Cụm cơ hội');
    return;
  }

  return withBusy('experiment-submit', btn, async () => {
    try {
      await api('/api/governance/experiments', {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
        body: payload,
      });
      closeModal('experiment-modal');
      toast(`Đã lưu thí nghiệm ${payload.experiment_id}`);
      if (typeof onSaved === 'function') await onSaved();
    } catch (err) {
      toast(`Lỗi lưu thí nghiệm: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

/* --- Postmortem Modal --- */

export async function openPostmortemModal(prefill = null, triggerEl = null) {
  const p = prefill || {};
  populateAppAndExpDatalists();

  if ($('pm-app-id')) $('pm-app-id').value = p.app_id || '';
  if ($('pm-exp-id')) $('pm-exp-id').value = p.experiment_id || '';
  if ($('pm-outcome')) $('pm-outcome').value = p.outcome || 'scale';
  if ($('pm-reason')) $('pm-reason').value = p.primary_failure_or_win_reason || '';
  if ($('pm-lessons')) $('pm-lessons').value = '';

  const desiredWatch = p.watch_slug || state.selectedSlug || '';
  populateWatchSelect($('pm-watch-select'), $('pm-watch-custom'), desiredWatch);
  openModal('postmortem-modal', triggerEl);
  await populateClusterSelect(
    $('pm-watch-select'),
    $('pm-cluster-select'),
    $('pm-cluster-custom'),
    p.cluster_slug || ''
  );
}

export async function submitPostmortemForm(btn, { onSaved } = {}) {
  const lessons = String($('pm-lessons')?.value || '')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
  const payload = {
    app_id: ($('pm-app-id')?.value || '').trim(),
    experiment_id: ($('pm-exp-id')?.value || '').trim() || null,
    watch_slug: readSelectOrCustom('pm-watch-select', 'pm-watch-custom'),
    cluster_slug: readSelectOrCustom('pm-cluster-select', 'pm-cluster-custom'),
    outcome: $('pm-outcome')?.value || 'scale',
    primary_failure_or_win_reason: ($('pm-reason')?.value || '').trim(),
    lessons,
  };
  if (!payload.app_id || !payload.primary_failure_or_win_reason) {
    toast('Cần nhập Mã ứng dụng và Lý do chính');
    return;
  }
  if (!payload.watch_slug || !payload.cluster_slug) {
    toast('Cần chọn hoặc nhập Watch và Cụm cơ hội');
    return;
  }

  return withBusy('postmortem-submit', btn, async () => {
    try {
      await api('/api/governance/postmortems', {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
        body: payload,
      });
      closeModal('postmortem-modal');
      toast(`Đã lưu bài học (${payload.outcome.toUpperCase()}) cho ${payload.app_id}`);
      if (typeof onSaved === 'function') await onSaved();
    } catch (err) {
      toast(`Lỗi lưu bài học: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

/* --- Manual FinOps Modal --- */

export function openManualFinopsModal(prefill = null, triggerEl = null) {
  const p = prefill || {};
  populateAppAndExpDatalists();
  if ($('fm-app-id')) $('fm-app-id').value = p.app_id || '';
  if ($('fm-days-live')) $('fm-days-live').value = String(p.days_live ?? 14);
  if ($('fm-orders')) $('fm-orders').value = String(p.paid_orders_count ?? 0);
  if ($('fm-net-rev')) $('fm-net-rev').value = String(p.net_revenue_usd ?? 0);
  if ($('fm-payment-fee')) $('fm-payment-fee').value = String(p.payment_fee_usd ?? 0);
  if ($('fm-ai-cost')) $('fm-ai-cost').value = String(p.ai_cost_usd ?? 0);
  if ($('fm-fixed-infra')) $('fm-fixed-infra').value = String(p.fixed_infra_usd ?? 0);
  if ($('fm-visitors')) $('fm-visitors').value = String(p.unique_visitors ?? 0);
  if ($('fm-starts')) $('fm-starts').value = String(p.tool_starts ?? 0);
  if ($('fm-completions')) $('fm-completions').value = String(p.tool_completions ?? 0);
  if ($('fm-ai-accepted')) $('fm-ai-accepted').value = String(p.ai_accepted ?? 0);
  if ($('fm-ai-overridden')) $('fm-ai-overridden').value = String(p.ai_overridden ?? 0);
  if ($('fm-shares')) $('fm-shares').value = String(p.share_exports ?? 0);
  if ($('fm-tfvc')) $('fm-tfvc').value = String(p.tfvc_median_sec ?? 0);
  openModal('finops-manual-modal', triggerEl);
}

export async function submitManualFinopsForm(btn, { onSaved } = {}) {
  const appId = ($('fm-app-id')?.value || '').trim();
  if (!appId) {
    toast('Cần nhập Mã ứng dụng (App ID)');
    return;
  }
  const payload = {
    days_live: parseIntVal('fm-days-live', 0),
    dispatch_alerts: true,
    metrics: {
      app_id: appId,
      paid_orders_count: parseIntVal('fm-orders', 0),
      net_revenue_usd: parseFloatVal('fm-net-rev', 0),
      payment_fee_usd: parseFloatVal('fm-payment-fee', 0),
      ai_cost_usd: parseFloatVal('fm-ai-cost', 0),
      fixed_infra_usd: parseFloatVal('fm-fixed-infra', 0),
      unique_visitors: parseIntVal('fm-visitors', 0),
      tool_starts: parseIntVal('fm-starts', 0),
      tool_completions: parseIntVal('fm-completions', 0),
      ai_accepted: parseIntVal('fm-ai-accepted', 0),
      ai_overridden: parseIntVal('fm-ai-overridden', 0),
      share_exports: parseIntVal('fm-shares', 0),
      tfvc_median_sec: parseFloatVal('fm-tfvc', 0),
    },
  };

  return withBusy('finops-manual', btn, async () => {
    try {
      const res = await api('/api/governance/finops/evaluate', {
        method: 'POST',
        timeoutMs: TIMEOUTS.FINOPS,
        body: payload,
      });
      closeModal('finops-manual-modal');
      const status = res?.decision?.status || res?.snapshot?.status || 'OK';
      toast(`FinOps ${appId}: ${status}`);
      if (typeof onSaved === 'function') await onSaved();
    } catch (err) {
      toast(`Lỗi đánh giá FinOps thủ công: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

export function initModalBindings() {
  if (bindingsInitialized) return;
  bindingsInitialized = true;

  const nameInput = $('nw-name');
  const slugInput = $('nw-slug');
  if (slugInput) {
    slugInput.addEventListener('input', () => {
      slugManuallyEdited = slugInput.value.trim().length > 0;
    });
  }
  if (nameInput && slugInput) {
    nameInput.addEventListener('input', () => {
      if (watchModalMode !== 'create' || slugManuallyEdited) return;
      slugInput.value = slugify(nameInput.value);
    });
  }

  const exWatch = $('ex-watch-select');
  const exWatchCustom = $('ex-watch-custom');
  const exCluster = $('ex-cluster-select');
  const exClusterCustom = $('ex-cluster-custom');
  if (exWatch) {
    exWatch.addEventListener('change', () => {
      syncCustomInput(exWatch, exWatchCustom);
      populateClusterSelect(exWatch, exCluster, exClusterCustom);
    });
  }
  if (exCluster) {
    exCluster.addEventListener('change', () => syncCustomInput(exCluster, exClusterCustom));
  }

  const pmWatch = $('pm-watch-select');
  const pmWatchCustom = $('pm-watch-custom');
  const pmCluster = $('pm-cluster-select');
  const pmClusterCustom = $('pm-cluster-custom');
  if (pmWatch) {
    pmWatch.addEventListener('change', () => {
      syncCustomInput(pmWatch, pmWatchCustom);
      populateClusterSelect(pmWatch, pmCluster, pmClusterCustom);
    });
  }
  if (pmCluster) {
    pmCluster.addEventListener('change', () => syncCustomInput(pmCluster, pmClusterCustom));
  }
}

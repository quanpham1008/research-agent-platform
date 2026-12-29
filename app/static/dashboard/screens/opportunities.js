/* Screen 2 — Cơ hội & Review (4-step stepper, KPIs, filter bar, quote-enriched cards & HITL review). */

import { api, TIMEOUTS } from '../api.js';
import { state, isFresh, markLoaded, nextSeq, isCurrentSeq } from '../state.js';
import {
  computeWatchStage,
  computeCalibrateReadiness,
  filterOpportunities,
  scopedAlerts,
} from '../logic.js';
import { esc, renderSkeleton, withBusy, toast } from '../ui.js';

let filtersRendered = false;

function currentWatch() {
  return (state.watches || []).find((w) => w.slug === state.selectedSlug) || null;
}

function selectedOpportunities() {
  if (!state.selectedSlug) return [];
  const list = state.opportunitiesByWatch[state.selectedSlug];
  return Array.isArray(list) ? list : [];
}

export function renderKPIs() {
  const watchesEl = document.getElementById('kpi-watches');
  if (!watchesEl) return;

  const activeWatches = (state.watches || []).filter((w) => w.active).length;
  watchesEl.textContent = String(activeWatches);

  const selectedEl = document.getElementById('kpi-watch-selected');
  if (selectedEl) {
    selectedEl.textContent = state.selectedSlug
      ? `Đang xem: ${state.selectedSlug}`
      : 'Chưa chọn watch';
  }

  const cachedOpps = state.selectedSlug
    ? state.opportunitiesByWatch[state.selectedSlug]
    : null;
  const hasLoadedOpps = Array.isArray(cachedOpps);
  const opps = hasLoadedOpps ? cachedOpps : [];
  const watch = currentWatch();
  const oppCount = hasLoadedOpps ? opps.length : Number(watch?.opportunity_count || 0);
  const builds = hasLoadedOpps
    ? opps.filter((o) => o && o.latest_verdict === 'BUILD').length
    : Number(watch?.build_count || 0);

  const oppsEl = document.getElementById('kpi-opps');
  if (oppsEl) oppsEl.textContent = String(oppCount);
  const buildsEl = document.getElementById('kpi-builds');
  if (buildsEl) buildsEl.textContent = `${builds} BUILD`;

  const readiness = computeCalibrateReadiness(
    state.calibrationReadiness,
    state.reviewsByKey,
    state.postmortems
  );
  const reviewCount = Math.max(
    Object.keys(state.reviewsByKey || {}).length,
    readiness.reviewApprove + readiness.reviewReject
  );
  const revEl = document.getElementById('kpi-reviews');
  if (revEl) revEl.textContent = String(reviewCount);
  const calEl = document.getElementById('kpi-cal-method');
  if (calEl) {
    calEl.textContent = `${state.calibration?.method || 'default_prior'} · ${readiness.totalDecisive}/${readiness.minRequired} quyết định`;
  }

  let unackedAlerts = 0;
  if (state.alertsSummary && typeof state.alertsSummary === 'object') {
    if (state.alertScope === 'all' || !state.selectedSlug) {
      unackedAlerts = Number(state.alertsSummary.unacknowledged_total || 0);
    } else {
      const byWatch = state.alertsSummary.unacknowledged_by_watch || {};
      unackedAlerts =
        Number(byWatch[state.selectedSlug] || 0) +
        Number(state.alertsSummary.unacknowledged_global || 0);
    }
  } else if (Array.isArray(state.alerts)) {
    unackedAlerts = scopedAlerts(state.alerts, state.alertScope, state.selectedSlug).filter(
      (a) => !a.acknowledged
    ).length;
  }
  const alertsEl = document.getElementById('kpi-alerts');
  if (alertsEl) alertsEl.textContent = String(unackedAlerts);
  const alertsScopeEl = document.getElementById('kpi-alerts-scope');
  if (alertsScopeEl) {
    alertsScopeEl.textContent =
      state.alertScope === 'all' ? 'Tất cả watch' : 'Của watch đang chọn';
  }
}

export function renderStepper() {
  const box = document.getElementById('opp-stepper');
  if (!box) return;
  const watch = currentWatch();
  const opps = selectedOpportunities();
  const stage = computeWatchStage(
    watch,
    opps,
    state.reviewsByKey,
    state.runningJobs
  );
  const readiness = computeCalibrateReadiness(
    state.calibrationReadiness,
    state.reviewsByKey,
    state.postmortems
  );

  box.innerHTML = `
    <div class="stepper" role="list" aria-label="Tiến độ xử lý Watch">
      ${stage.steps
        .map((step) => {
          const cls =
            step.status === 'done'
              ? 'is-done'
              : step.status === 'current'
                ? 'is-current'
                : '';
          let desc = step.desc;
          let ctaHtml = '';
          if (step.action) {
            if (step.action.action === 'job') {
              ctaHtml = `<button class="btn sm primary" type="button" data-action="job" data-kind="${esc(step.action.kind)}">${esc(step.action.label)}</button>`;
            } else {
              ctaHtml = `<button class="btn sm primary" type="button" data-action="${esc(step.action.action)}">${esc(step.action.label)}</button>`;
            }
          } else if (step.key === 'review' && stage.currentStep === 4) {
            desc = `Mẫu quyết định: ${readiness.totalDecisive}/${readiness.minRequired} · ${stage.buildCount} cụm BUILD.`;
            if (readiness.ready) {
              ctaHtml =
                '<button class="btn sm" type="button" data-action="goto-screen" data-screen="weights">Hiệu chỉnh trọng số</button>';
            }
          }
          return `
            <div class="step ${cls}" role="listitem">
              <div class="step-head">
                <span class="step-num">${step.status === 'done' ? '✓' : step.num}</span>
                <span class="step-title">${esc(step.title)}</span>
              </div>
              <p class="step-desc">${esc(desc)}</p>
              ${ctaHtml ? `<div class="step-cta">${ctaHtml}</div>` : ''}
            </div>
          `;
        })
        .join('')}
    </div>
  `;
}

export function renderOpportunityFilters() {
  const box = document.getElementById('opp-filters');
  if (!box) return;
  if (!filtersRendered || !box.firstElementChild) {
    filtersRendered = true;
    const f = state.oppFilters;
    box.innerHTML = `
      <div class="filter-bar" role="region" aria-label="Lọc và sắp xếp cơ hội">
        <select id="opp-filter-verdict" data-filter="verdict" aria-label="Lọc theo kết luận">
          <option value="all" ${f.verdict === 'all' ? 'selected' : ''}>Kết luận: Tất cả</option>
          <option value="BUILD" ${f.verdict === 'BUILD' ? 'selected' : ''}>BUILD</option>
          <option value="REVIEW" ${f.verdict === 'REVIEW' ? 'selected' : ''}>REVIEW</option>
          <option value="SKIP" ${f.verdict === 'SKIP' ? 'selected' : ''}>SKIP</option>
        </select>
        <select id="opp-filter-review" data-filter="review" aria-label="Lọc theo trạng thái duyệt">
          <option value="all" ${f.review === 'all' ? 'selected' : ''}>Duyệt: Tất cả</option>
          <option value="unreviewed" ${f.review === 'unreviewed' ? 'selected' : ''}>Chưa duyệt</option>
          <option value="approve" ${f.review === 'approve' ? 'selected' : ''}>Approve</option>
          <option value="watch" ${f.review === 'watch' ? 'selected' : ''}>Watch</option>
          <option value="reject" ${f.review === 'reject' ? 'selected' : ''}>Reject</option>
        </select>
        <input
          id="opp-filter-query"
          type="search"
          data-filter="query"
          value="${esc(f.query || '')}"
          placeholder="Tìm theo tên, slug, từ khóa hoặc trích dẫn..."
          aria-label="Tìm kiếm cơ hội"
        />
        <select id="opp-filter-sort" data-filter="sort" aria-label="Sắp xếp cơ hội">
          <option value="score" ${f.sort === 'score' ? 'selected' : ''}>Sắp xếp: Điểm cao nhất</option>
          <option value="growth" ${f.sort === 'growth' ? 'selected' : ''}>Tăng trưởng cao nhất</option>
          <option value="authors" ${f.sort === 'authors' ? 'selected' : ''}>Nhiều tác giả nhất</option>
          <option value="mentions" ${f.sort === 'mentions' ? 'selected' : ''}>Nhiều mentions nhất</option>
        </select>
      </div>
    `;
  }
}

function renderQuotePreview(quotes) {
  const list = Array.isArray(quotes)
    ? quotes.filter((q) => q && q.quote).slice(0, 2)
    : [];
  if (!list.length) return '';
  return `
    <div class="quote-preview">
      <div class="quote-list">
        ${list
          .map((q) => {
            const rating =
              q.rating !== null && q.rating !== undefined && q.rating !== ''
                ? `${q.rating}★`
                : '';
            return `
              <blockquote class="quote-box">
                <div>“${esc(q.quote)}”</div>
                <div class="quote-meta">
                  ${q.platform ? `<span><code>${esc(q.platform)}</code></span>` : ''}
                  ${q.market ? `<span>${esc(String(q.market).toUpperCase())}</span>` : ''}
                  ${rating ? `<span>${esc(rating)}</span>` : ''}
                </div>
              </blockquote>
            `;
          })
          .join('')}
      </div>
    </div>
  `;
}

export function renderOpportunityList() {
  const box = document.getElementById('tab-opportunities');
  if (!box) return;

  if (!state.selectedSlug) {
    box.innerHTML = `
      <div class="card empty-state">
        <div>Chưa có Watch nào. Hãy tạo Watch đầu tiên hoặc dùng Niche Scout để khám phá ngách tiềm năng.</div>
        <div class="toolbar-actions">
          <button class="btn primary sm" type="button" data-action="new-watch">+ Tạo Watch</button>
          <button class="btn sm" type="button" data-action="goto-screen" data-screen="scout">Mở Khám phá &amp; Watch</button>
        </div>
      </div>
    `;
    return;
  }

  const opps = selectedOpportunities();
  if (!opps.length) {
    box.innerHTML = `
      <div class="card empty-state">
        <div>Watch <b>${esc(state.selectedSlug)}</b> chưa có cụm cơ hội nào. Hãy chạy <b>Thu thập</b> rồi chạy <b>Phân tích</b>.</div>
        <div class="toolbar-actions">
          <button class="btn sm" type="button" data-action="job" data-kind="collect">Bắt đầu Thu thập</button>
          <button class="btn primary sm" type="button" data-action="job" data-kind="analyze">Chạy Phân tích</button>
        </div>
      </div>
    `;
    return;
  }

  const filtered = filterOpportunities(opps, state.reviewsByKey, {
    ...state.oppFilters,
    watchSlug: state.selectedSlug,
  });

  if (!filtered.length) {
    box.innerHTML = `
      <div class="card empty-state">
        <div>Không có cụm cơ hội nào khớp bộ lọc hiện tại (${opps.length} cụm tổng cộng).</div>
        <button class="btn sm" type="button" data-action="reset-opp-filters">Xóa bộ lọc</button>
      </div>
    `;
    return;
  }

  box.innerHTML = filtered
    .map((c) => {
      const key = `${state.selectedSlug}:${c.cluster_slug}`;
      const rev = state.reviewsByKey[key];
      const curLabel = rev ? rev.label : null;
      const curNote =
        key in state.noteDrafts
          ? state.noteDrafts[key]
          : rev
            ? rev.note || ''
            : '';
      const score =
        Number.isFinite(Number(c.latest_score)) && c.latest_score !== null
          ? Number(c.latest_score).toFixed(1)
          : '–';
      const growth =
        c.growth_pct !== null && c.growth_pct !== undefined
          ? `${c.growth_pct > 0 ? '+' : ''}${c.growth_pct}%`
          : 'n/a';
      const conf = c.confidence ? String(c.confidence).toUpperCase() : '';
      const confClass =
        conf === 'HIGH'
          ? 'high-conf'
          : conf === 'MEDIUM'
            ? 'medium-conf'
            : conf === 'LOW'
              ? 'low-conf'
              : '';

      return `
        <article class="card">
          <div class="opp-header">
            <div>
              <h3 class="opp-title">${esc(c.title)}</h3>
              <div class="opp-desc">${esc(c.description)}</div>
            </div>
            <div class="opp-score">
              <div>${score}<span class="opp-score-max">/100</span></div>
              <span class="pill ${esc((c.latest_verdict || '').toLowerCase())}">${esc(c.latest_verdict || 'REVIEW')}</span>
            </div>
          </div>
          <div class="meta-row">
            <span class="pill ${esc(c.trend_status || 'emerging')}">${esc(c.trend_status || 'emerging')} · ${Number(c.weeks_active || 1)}w · tăng ${esc(growth)}</span>
            ${conf ? `<span class="pill ${confClass}">Tin cậy ${esc(conf)}</span>` : ''}
            ${c.platform_verdict ? `<span class="pill info">${esc(c.platform_verdict)}</span>` : ''}
            <span><b>${Number(c.unique_authors || 0)}</b> tác giả (${Number(c.total_mentions || 0)} mentions)</span>
            <span>Nguồn: <code>${esc((c.platforms || []).join(', ') || '—')}</code></span>
            <span>Thị trường: <code>${esc((c.markets || []).map((m) => String(m).toUpperCase()).join(', ') || '—')}</code></span>
            ${curLabel ? `<span class="pill ${esc(curLabel)}">HITL: ${esc(curLabel.toUpperCase())}</span>` : ''}
          </div>
          ${renderQuotePreview(c.evidence_quotes)}
          <div class="review-bar">
            <button class="btn sm approve ${curLabel === 'approve' ? 'selected' : ''}" type="button" data-action="review" data-cluster="${esc(c.cluster_slug)}" data-label="approve">Approve</button>
            <button class="btn sm watch ${curLabel === 'watch' ? 'selected' : ''}" type="button" data-action="review" data-cluster="${esc(c.cluster_slug)}" data-label="watch">Watch</button>
            <button class="btn sm reject ${curLabel === 'reject' ? 'selected' : ''}" type="button" data-action="review" data-cluster="${esc(c.cluster_slug)}" data-label="reject">Reject</button>
            <input
              class="note-input"
              type="text"
              data-note-input="${esc(c.cluster_slug)}"
              data-note-key="${esc(key)}"
              value="${esc(curNote)}"
              placeholder="Ghi chú đánh giá (lý do duyệt/loại)..."
              aria-label="Ghi chú cho cụm ${esc(c.title)}"
            />
            <button class="btn sm" type="button" data-action="open-cluster-detail" data-cluster="${esc(c.cluster_slug)}">Chi tiết &amp; Xu hướng</button>
            <button class="btn sm primary" type="button" data-action="deep-dive" data-cluster="${esc(c.cluster_slug)}">Deep-Dive</button>
          </div>
        </article>
      `;
    })
    .join('');
}

export function renderOpportunitiesScreen() {
  renderStepper();
  renderKPIs();
  renderOpportunityFilters();
  renderOpportunityList();
}

export function resetOpportunityFilters() {
  state.oppFilters = { verdict: 'all', review: 'all', query: '', sort: 'score' };
  filtersRendered = false;
  renderOpportunityFilters();
  renderOpportunityList();
}

export async function loadOpportunitiesScreen({ force = false } = {}) {
  const slug = state.selectedSlug;
  state.opportunities = selectedOpportunities();
  renderStepper();
  renderKPIs();
  renderOpportunityFilters();

  const box = document.getElementById('tab-opportunities');
  if (!slug) {
    state.opportunities = [];
    renderOpportunitiesScreen();
    return;
  }

  const cacheKey = `opps:${slug}`;
  if (!force && isFresh(cacheKey) && Array.isArray(state.opportunitiesByWatch[slug])) {
    state.opportunities = state.opportunitiesByWatch[slug];
    renderOpportunitiesScreen();
    return;
  }

  const seq = nextSeq('opps');
  if (box) box.innerHTML = renderSkeleton(3);

  try {
    const [opps, reviews] = await Promise.all([
      api(`/api/watches/${encodeURIComponent(slug)}/opportunities?limit=50`, {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'opps-load',
      }),
      api(`/api/reviews?watch=${encodeURIComponent(slug)}&limit=200`, {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'reviews-load',
      }),
    ]);
    if (!isCurrentSeq('opps', seq)) return;

    const list = Array.isArray(opps) ? opps : [];
    state.opportunities = list;
    state.opportunitiesByWatch[slug] = list;

    for (const r of Array.isArray(reviews) ? reviews : []) {
      if (r && r.watch_slug && r.cluster_slug) {
        state.reviewsByKey[`${r.watch_slug}:${r.cluster_slug}`] = r;
      }
    }
    markLoaded(cacheKey);
    renderOpportunitiesScreen();
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('opps', seq)) return;
    toast(`Lỗi tải cơ hội: ${err && err.message ? err.message : String(err)}`);
    if (box) {
      box.innerHTML = `
        <div class="card empty-state">
          <div>Không tải được danh sách cơ hội: ${esc(err && err.message ? err.message : String(err))}</div>
          <button class="btn sm" type="button" data-action="refresh">Thử lại</button>
        </div>
      `;
    }
  }
}

export async function submitReviewAction(clusterSlug, label, btn, { onReviewSaved } = {}) {
  if (!state.selectedSlug || !clusterSlug || !label) return;
  const key = `${state.selectedSlug}:${clusterSlug}`;
  const noteInput = document.querySelector(
    `[data-note-input="${CSS.escape(clusterSlug)}"]`
  );
  const note = noteInput ? noteInput.value : state.noteDrafts[key] || '';

  return withBusy(`review:${key}`, btn, async () => {
    try {
      const saved = await api('/api/reviews', {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
        body: {
          watch_slug: state.selectedSlug,
          cluster_slug: clusterSlug,
          label,
          note,
        },
      });
      state.reviewsByKey[key] = saved;
      delete state.noteDrafts[key];
      renderOpportunitiesScreen();
      toast(`Đã lưu nhãn ${label.toUpperCase()} cho ${clusterSlug}`);
      if (typeof onReviewSaved === 'function') await onReviewSaved();
    } catch (err) {
      toast(`Lỗi lưu đánh giá: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

/* Slide-over Cluster Detail Drawer: SVG sparkline, weekly table, 5 score bars, quotes & 1-click CTAs. */

import { api, TIMEOUTS } from './api.js';
import { state, nextSeq, isCurrentSeq } from './state.js';
import { buildSparklineData } from './logic.js';
import { esc, labelTables, renderSkeleton } from './ui.js';

const SCORE_AXES = [
  ['odi', 'ODI (Cơ hội chưa được đáp ứng)'],
  ['wtp', 'WTP (Sẵn sàng trả tiền)'],
  ['freq', 'Tần suất (Độ lặp lại & lan rộng)'],
  ['trend', 'Xu hướng (Đà tăng trưởng)'],
  ['feasibility', 'Khả thi (Phù hợp năng lực đội ngũ)'],
];

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ');

let scrim = null;
let drawer = null;
let titleEl = null;
let bodyEl = null;
let footerEl = null;
let lastFocus = null;
let listenersBound = false;

function isSafeHttpUrl(url) {
  if (!url) return false;
  return /^https?:\/\//i.test(String(url).trim());
}

function buildDrawer() {
  if (drawer) return;
  scrim = document.createElement('div');
  scrim.className = 'detail-scrim';
  scrim.hidden = true;

  drawer = document.createElement('aside');
  drawer.className = 'detail-drawer';
  drawer.setAttribute('role', 'dialog');
  drawer.setAttribute('aria-modal', 'true');
  drawer.setAttribute('aria-labelledby', 'detail-drawer-title');
  drawer.setAttribute('aria-hidden', 'true');

  const header = document.createElement('header');
  titleEl = document.createElement('h2');
  titleEl.id = 'detail-drawer-title';
  titleEl.textContent = 'Chi tiết cụm cơ hội';

  const closeBtn = document.createElement('button');
  closeBtn.className = 'btn sm';
  closeBtn.type = 'button';
  closeBtn.textContent = 'Đóng';
  closeBtn.addEventListener('click', closeClusterDetailDrawer);
  header.append(titleEl, closeBtn);

  bodyEl = document.createElement('div');
  bodyEl.className = 'detail-body';
  bodyEl.setAttribute('tabindex', '-1');

  footerEl = document.createElement('footer');

  drawer.append(header, bodyEl, footerEl);
  document.body.append(scrim, drawer);

  scrim.addEventListener('click', closeClusterDetailDrawer);
  drawer.addEventListener('keydown', handleDrawerKeydown);

  if (!listenersBound) {
    listenersBound = true;
    document.addEventListener('guide-drawer:open', closeClusterDetailDrawer);
    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (!isDetailDrawerOpen()) return;
      if (document.querySelector('.modal-backdrop.open')) return;
      if (window.GuideDrawer && typeof window.GuideDrawer.isOpen === 'function' && window.GuideDrawer.isOpen()) {
        return;
      }
      event.preventDefault();
      closeClusterDetailDrawer();
    });
  }
}

function handleDrawerKeydown(event) {
  if (event.key !== 'Tab' || !drawer) return;
  const focusables = [...drawer.querySelectorAll(FOCUSABLE)].filter((el) => !el.hidden);
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

export function isDetailDrawerOpen() {
  return Boolean(drawer && drawer.classList.contains('open'));
}

export function closeClusterDetailDrawer() {
  if (!isDetailDrawerOpen()) return;
  drawer.classList.remove('open');
  drawer.setAttribute('aria-hidden', 'true');
  scrim.hidden = true;
  if (!(window.GuideDrawer && typeof window.GuideDrawer.isOpen === 'function' && window.GuideDrawer.isOpen())) {
    document.documentElement.classList.remove('drawer-open');
  }
  if (lastFocus && lastFocus.isConnected && typeof lastFocus.focus === 'function') {
    lastFocus.focus();
  }
  lastFocus = null;
}

const RECENT_WEEKLY_LIMIT = 8;

function renderWeeklyTableRows(items) {
  return items
    .map(
      (m) => `
      <tr>
        <td class="nowrap"><code>${esc(m.week)}</code></td>
        <td class="num">${Number(m.mentions || 0)}</td>
        <td class="num">${Number(m.unique_authors || 0)}</td>
        <td class="num">${m.score !== null && m.score !== undefined ? Number(m.score).toFixed(1) : '—'}</td>
      </tr>
    `
    )
    .join('');
}

function renderWeeklyTable(items) {
  return `
    <div class="table-wrap" style="margin-top:8px;">
      <table>
        <thead><tr><th>Tuần</th><th class="num">Mentions</th><th class="num">Tác giả</th><th class="num">Điểm</th></tr></thead>
        <tbody>${renderWeeklyTableRows(items)}</tbody>
      </table>
    </div>
  `;
}

function renderSparklineSection(weeklyMetrics) {
  const list = Array.isArray(weeklyMetrics) ? weeklyMetrics : [];
  if (!list.length) {
    return '<p class="muted">Chưa có dữ liệu lịch sử theo tuần cho cụm này.</p>';
  }
  const spark = buildSparklineData(list, 440, 84);
  const circles = spark.points
    .map(
      (p) =>
        `<circle cx="${p.x}" cy="${p.y}" r="3" fill="var(--accent)"><title>${esc(p.week)}: ${p.mentions} mentions</title></circle>`
    )
    .join('');

  const reversed = list.slice().reverse();
  const recent = reversed.slice(0, RECENT_WEEKLY_LIMIT);
  const older = reversed.slice(RECENT_WEEKLY_LIMIT);
  const olderHtml = older.length
    ? `
      <details class="weekly-more">
        <summary>Xem thêm ${older.length} tuần trước đó</summary>
        ${renderWeeklyTable(older)}
      </details>
    `
    : '';

  return `
    <div class="sparkline">
      <svg viewBox="0 0 ${spark.width} ${spark.height}" role="img" aria-label="Biểu đồ xu hướng mentions theo tuần">
        <path d="${spark.areaPath}" fill="var(--accent-soft)" />
        <path d="${spark.path}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
        ${circles}
      </svg>
    </div>
    ${renderWeeklyTable(recent)}
    ${olderHtml}
  `;
}

function renderScoreBars(featureSnapshot) {
  const snap = featureSnapshot && typeof featureSnapshot === 'object' ? featureSnapshot : {};
  const hasAny = SCORE_AXES.some(([k]) => snap[k] !== undefined && snap[k] !== null);
  if (!hasAny) {
    return '<p class="muted">Chưa có chi tiết điểm thành phần (chạy Phân tích để cập nhật).</p>';
  }
  return `
    <div class="weights-bars">
      ${SCORE_AXES.map(([key, label]) => {
        const raw = Number(snap[key] ?? 0);
        const pct = Math.max(0, Math.min(100, Math.round((Number.isFinite(raw) ? raw : 0) * 100)));
        const tone = pct >= 70 ? 'ok' : pct >= 45 ? 'warn' : 'danger';
        return `
          <div class="weight-row">
            <div class="weight-head">
              <span>${esc(label)}</span>
              <span class="num"><b>${pct}/100</b></span>
            </div>
            <div class="progress-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="${esc(label)}">
              <div class="progress-fill ${tone}" style="width:${pct}%"></div>
            </div>
          </div>
        `;
      }).join('')}
    </div>
  `;
}

function renderQuotes(quotes) {
  const list = Array.isArray(quotes) ? quotes.filter((q) => q && q.quote) : [];
  if (!list.length) {
    return '<p class="muted">Cụm này được phân tích trước bản cập nhật lưu trích dẫn — bấm Phân tích lại hoặc Deep-Dive để xem đầy đủ trích dẫn.</p>';
  }
  return `
    <div class="quote-list">
      ${list
        .map((q) => {
          const rating = q.rating !== null && q.rating !== undefined && q.rating !== '' ? `${q.rating}★` : '';
          const link = isSafeHttpUrl(q.url)
            ? `<a href="${esc(q.url)}" target="_blank" rel="noopener noreferrer">Nguồn gốc</a>`
            : '';
          return `
            <blockquote class="quote-box">
              <div>“${esc(q.quote)}”</div>
              <div class="quote-meta">
                ${q.platform ? `<span><code>${esc(q.platform)}</code></span>` : ''}
                ${q.market ? `<span>${esc(String(q.market).toUpperCase())}</span>` : ''}
                ${rating ? `<span>${esc(rating)}</span>` : ''}
                ${q.kind ? `<span>${esc(q.kind)}</span>` : ''}
                ${link}
              </div>
            </blockquote>
          `;
        })
        .join('')}
    </div>
  `;
}

function renderTerms(terms) {
  const list = Array.isArray(terms) ? terms.filter(Boolean) : [];
  if (!list.length) return '';
  return `
    <div style="margin-top:16px;">
      <h3 class="section-title">Từ khóa nổi bật</h3>
      <div class="term-list">
        ${list.map((t) => `<span class="term-chip">${esc(t)}</span>`).join('')}
      </div>
    </div>
  `;
}

function renderDetailContent(watchSlug, data) {
  const c = data.cluster || {};
  const weekly = data.weekly_metrics || [];
  const score = Number.isFinite(Number(c.latest_score)) && c.latest_score !== null ? Number(c.latest_score).toFixed(1) : '–';
  const growth = c.growth_pct !== null && c.growth_pct !== undefined ? `${c.growth_pct > 0 ? '+' : ''}${c.growth_pct}%` : 'n/a';
  const conf = c.confidence ? String(c.confidence).toUpperCase() : '';
  const confClass = conf === 'HIGH' ? 'high-conf' : conf === 'MEDIUM' ? 'medium-conf' : conf === 'LOW' ? 'low-conf' : '';

  titleEl.textContent = c.title || c.cluster_slug || 'Chi tiết cụm cơ hội';

  bodyEl.innerHTML = `
    <div class="meta-row" style="margin-top:0;">
      <span class="pill ${esc((c.latest_verdict || '').toLowerCase())}">${esc(c.latest_verdict || 'REVIEW')} · ${score}/100</span>
      <span class="pill ${esc(c.trend_status || 'emerging')}">${esc(c.trend_status || 'emerging')} · ${Number(c.weeks_active || 1)}w · ${esc(growth)}</span>
      ${conf ? `<span class="pill ${confClass}">Tin cậy: ${esc(conf)}</span>` : ''}
      ${c.platform_verdict ? `<span class="pill info">${esc(c.platform_verdict)}</span>` : ''}
    </div>
    ${c.description ? `<p style="margin:0 0 12px;">${esc(c.description)}</p>` : ''}
    <div class="meta-row">
      <span><b>${Number(c.unique_authors || 0)}</b> tác giả (${Number(c.total_mentions || 0)} mentions)</span>
      ${c.wtp_explicit_count ? `<span><b>${Number(c.wtp_explicit_count)}</b> tín hiệu WTP rõ ràng</span>` : ''}
      <span>Nền tảng: <code>${esc((c.platforms || []).join(', ') || '—')}</code></span>
      <span>Thị trường: <code>${esc((c.markets || []).map((m) => String(m).toUpperCase()).join(', ') || '—')}</code></span>
    </div>

    <div style="margin-top:16px;">
      <h3 class="section-title">Xu hướng theo tuần</h3>
      ${renderSparklineSection(weekly)}
    </div>

    <div style="margin-top:16px;">
      <h3 class="section-title">5 trục chấm điểm thành phần</h3>
      ${renderScoreBars(c.feature_snapshot)}
    </div>

    <div style="margin-top:16px;">
      <h3 class="section-title">Trích dẫn nguyên văn (${(c.evidence_quotes || []).length})</h3>
      ${renderQuotes(c.evidence_quotes)}
    </div>

    ${renderTerms(c.top_terms)}
  `;

  footerEl.innerHTML = `
    <button class="btn" type="button" data-action="drawer-deep-dive" data-cluster="${esc(c.cluster_slug)}">Chạy Deep-Dive</button>
    <button class="btn primary" type="button" data-action="drawer-new-experiment" data-watch="${esc(watchSlug)}" data-cluster="${esc(c.cluster_slug)}">Tạo thí nghiệm 14 ngày</button>
  `;

  labelTables(bodyEl);
}

export async function openClusterDetailDrawer(watchSlug, clusterSlug, triggerEl) {
  if (!watchSlug || !clusterSlug) return;
  buildDrawer();

  if (!isDetailDrawerOpen()) {
    lastFocus = triggerEl || document.activeElement;
  }
  scrim.hidden = false;
  document.documentElement.classList.add('drawer-open');
  drawer.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');

  const cacheKey = `${watchSlug}:${clusterSlug}`;
  const seq = nextSeq('cluster-detail');
  const cached = state.clusterDetailsByKey[cacheKey];

  if (cached) {
    renderDetailContent(watchSlug, cached);
    bodyEl.focus();
    return;
  }

  titleEl.textContent = clusterSlug;
  bodyEl.innerHTML = renderSkeleton(3);
  footerEl.innerHTML = '';
  bodyEl.focus();

  try {
    const data = await api(
      `/api/watches/${encodeURIComponent(watchSlug)}/clusters/${encodeURIComponent(clusterSlug)}`,
      { timeoutMs: TIMEOUTS.READ, abortKey: 'cluster-detail' }
    );
    if (!isCurrentSeq('cluster-detail', seq)) return;
    state.clusterDetailsByKey[cacheKey] = data;
    renderDetailContent(watchSlug, data);
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('cluster-detail', seq)) return;
    bodyEl.innerHTML = `
      <div class="card empty-state">
        <div>Không tải được chi tiết cụm: ${esc(err && err.message ? err.message : String(err))}</div>
        <button class="btn sm" type="button" data-action="open-cluster-detail" data-cluster="${esc(clusterSlug)}">Thử lại</button>
      </div>
    `;
  }
}

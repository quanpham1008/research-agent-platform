/* Screen 1 — Khám phá & Watch (Quản lý Watch · Tìm ngách · Lịch sử Job). */

import { api, TIMEOUTS } from '../api.js';
import { state, isFresh, markLoaded, nextSeq, isCurrentSeq } from '../state.js';
import { esc, fmtDate, fmtDateHtml, labelTables, renderSkeleton, withBusy, toast } from '../ui.js';

const STUCK_AFTER_MIN = 120;
const JOB_KIND_FILTERS = [
  ['all', 'Tất cả'],
  ['collect', 'collect'],
  ['analyze', 'analyze'],
  ['cleanup', 'cleanup'],
  ['deep_dive', 'deep_dive'],
];

function parseDateMs(iso) {
  if (!iso) return null;
  const raw = String(iso);
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : `${raw}Z`);
  return Number.isNaN(d.getTime()) ? null : d.getTime();
}

function formatDuration(startedAt, finishedAt) {
  const s = parseDateMs(startedAt);
  if (s === null) return '—';
  const e = finishedAt ? parseDateMs(finishedAt) : Date.now();
  if (e === null) return '—';
  const sec = Math.max(0, Math.round((e - s) / 1000));
  if (sec < 60) return `${sec}s`;
  const min = Math.floor(sec / 60);
  const rem = sec % 60;
  if (min < 60) return rem ? `${min}m${rem}s` : `${min}m`;
  const hr = Math.floor(min / 60);
  return `${hr}h${min % 60}m`;
}

function formatJobStats(stats) {
  if (!stats || typeof stats !== 'object') return '—';
  let fetched = 0;
  let created = 0;
  let connectors = 0;
  for (const val of Object.values(stats)) {
    if (!val || typeof val !== 'object') continue;
    connectors += 1;
    fetched += Number(val.fetched || 0);
    created += Number(val.new || 0);
  }
  if (!connectors) return '—';
  return `${fetched} lấy · ${created} mới (${connectors} nguồn)`;
}

function jobStatusPill(j) {
  if (j.status === 'done') return '<span class="pill ok">xong</span>';
  if (j.status === 'partial') return '<span class="pill warn">một phần</span>';
  if (j.status === 'rate_limited') return '<span class="pill danger">giới hạn</span>';
  if (j.status === 'failed') return '<span class="pill danger">lỗi</span>';
  const startedMs = parseDateMs(j.started_at);
  const mins = startedMs !== null ? Math.round((Date.now() - startedMs) / 60000) : 0;
  if (mins > STUCK_AFTER_MIN) {
    return `<span class="pill danger">kẹt? (${Math.round(mins / 60)} giờ)</span>`;
  }
  return '<span class="pill warn">đang chạy</span>';
}

function renderSubtabs() {
  const cur = state.scoutSubtab || 'watches';
  const runningCount = (state.runningJobs || []).length;
  const tabs = [
    ['watches', `Quản lý Watch (${(state.watches || []).length})`],
    ['niche-scout', 'Tìm ngách (Niche Scout)'],
    ['jobs', runningCount ? `Lịch sử Job (${runningCount} đang chạy)` : 'Lịch sử Job'],
  ];
  return `
    <div class="subtabs" role="tablist" aria-label="Phân mục Khám phá &amp; Watch">
      ${tabs
        .map(
          ([id, label]) => `
        <button
          class="subtab"
          type="button"
          role="tab"
          aria-selected="${cur === id ? 'true' : 'false'}"
          data-action="scout-subtab"
          data-subtab="${id}"
        >${esc(label)}</button>
      `
        )
        .join('')}
    </div>
  `;
}

function renderWatchesSubtab() {
  const watches = state.watches || [];
  const rows = watches
    .map((w) => {
      const markets = (w.markets || []).map((m) => String(m).toUpperCase()).join(' / ') || '—';
      const srcCount = Array.isArray(w.sources) ? w.sources.length : 0;
      const oppCount = Number(w.opportunity_count || 0);
      const buildCount = Number(w.build_count || 0);
      const isSelected = w.slug === state.selectedSlug;
      return `
        <tr>
          <td>
            <div><b>${esc(w.name)}</b> ${isSelected ? '<span class="pill info">Đang chọn</span>' : ''}</div>
            <div class="muted"><code>${esc(w.slug)}</code></div>
          </td>
          <td class="nowrap">${esc(markets)}</td>
          <td class="num">${srcCount} nguồn</td>
          <td>${
            w.keywords_expanded
              ? '<span class="pill ok">Đã mở rộng</span>'
              : '<span class="pill warn">Chờ mở rộng</span>'
          }</td>
          <td class="num">${oppCount} cụm · <b>${buildCount}</b> BUILD</td>
          <td>${
            w.active
              ? '<span class="pill ok">Hoạt động</span>'
              : '<span class="pill warn">Tạm dừng</span>'
          }</td>
          <td class="col-actions">
            <div class="cell-actions">
              <button class="btn sm primary" type="button" data-action="select-watch-and-open" data-slug="${esc(w.slug)}">Xem cơ hội</button>
              <button class="btn sm" type="button" data-action="edit-watch" data-slug="${esc(w.slug)}">Sửa</button>
              <button class="btn sm" type="button" data-action="toggle-watch-active" data-slug="${esc(w.slug)}" data-active="${w.active ? 'false' : 'true'}">${w.active ? 'Tạm dừng' : 'Bật lại'}</button>
            </div>
          </td>
        </tr>
      `;
    })
    .join('');

  return `
    <div class="card toolbar-card">
      <span class="muted">Quản lý danh sách Watch đang theo dõi thị trường, nguồn thu thập và từ khóa.</span>
      <div class="toolbar-actions">
        <button class="btn primary sm" type="button" data-action="new-watch">+ Tạo Watch mới</button>
      </div>
    </div>
    <div class="card table-wrap">
      <h2 class="section-title">Danh sách Watch</h2>
      <table class="stack-md">
        <thead>
          <tr>
            <th>Ngách &amp; Slug</th>
            <th>Thị trường</th>
            <th class="num">Nguồn bật</th>
            <th>Từ khóa</th>
            <th class="num">Cơ hội</th>
            <th>Trạng thái</th>
            <th class="col-actions">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          ${rows || '<tr><td colspan="7" class="muted">Chưa có Watch nào. Bấm “+ Tạo Watch mới” hoặc chuyển sang tab “Tìm ngách” để quét ý tưởng.</td></tr>'}
        </tbody>
      </table>
    </div>
  `;
}

function renderNicheScoutSubtab() {
  const res = state.scoutResults;
  const mode = res?.mode || 'blue-ocean';
  const cacheStatus = res
    ? `
      <div class="meta-row" style="margin:0 0 12px;">
        <span class="pill ${res.cached ? 'info' : 'ok'}">
          ${res.cached ? 'Dữ liệu từ cache 24h' : 'Vừa quét trực tiếp'}
        </span>
        <span class="muted">Chế độ: <code>${esc(mode)}</code>${res.cached_at ? ` · cập nhật ${esc(fmtDate(res.cached_at))}` : ''}</span>
        <button class="btn sm" type="button" data-action="scout" data-mode="${esc(mode)}" data-refresh="true">Quét lại trực tiếp</button>
      </div>
    `
    : '';

  const niches = Array.isArray(res?.niches) ? res.niches : [];
  const tableHtml = niches.length
    ? `
      <div class="card table-wrap">
        <h2 class="section-title">Kết quả tìm ngách (${niches.length} ngách)</h2>
        ${cacheStatus}
        <table>
          <thead>
            <tr>
              <th class="num">#</th>
              <th>Ngách</th>
              <th class="num">Điểm</th>
              <th class="num">Số app</th>
              <th class="num">% bất mãn</th>
              <th class="col-actions">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            ${niches
              .map(
                (n, i) => `
              <tr>
                <td class="num">${i + 1}</td>
                <td>
                  <div><b>${esc(n.name)}</b> <span class="muted">(<code>${esc(n.slug)}</code>)</span></div>
                  ${n.description ? `<div class="muted" style="font-size:12.5px;">${esc(n.description)}</div>` : ''}
                </td>
                <td class="num"><b>${esc(n.score)}</b></td>
                <td class="num">${Number(n.apps_found || 0)}</td>
                <td class="num">${esc(n.dissatisfaction_pct)}%</td>
                <td class="col-actions">
                  <button class="btn sm primary" type="button" data-action="watch-from-scout" data-scout-idx="${i}">+ Tạo Watch</button>
                </td>
              </tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
    `
    : `
      <div class="card empty-state">
        <div class="muted">Chưa có kết quả Niche Scout trong phiên này. Bấm một trong hai chế độ quét ở trên (kết quả được cache 24 giờ để tiết kiệm quota).</div>
      </div>
    `;

  return `
    <div class="card toolbar-card toolbar-start">
      <button class="btn primary" type="button" data-action="scout" data-mode="blue-ocean">Quét Blue-Ocean (8 ngách nhỏ)</button>
      <button class="btn" type="button" data-action="scout" data-mode="broad">Quét Broad Top-5</button>
      <span class="muted">Đo độ bất mãn trên App Store + Google Trends, cache 24h.</span>
    </div>
    ${tableHtml}
  `;
}

function renderJobsSubtab() {
  const filter = state.jobKindFilter || 'all';
  const allJobs = Array.isArray(state.jobs) ? state.jobs : [];
  const jobs = filter === 'all' ? allJobs : allJobs.filter((j) => j && j.job === filter);
  const anyError = jobs.some((j) => j && j.error);

  const filterHtml = `
    <div class="filter-bar">
      <div class="filter-group" role="group" aria-label="Lọc theo loại job">
        ${JOB_KIND_FILTERS.map(
          ([kind, label]) => `
          <button
            class="btn sm ${filter === kind ? 'selected-ok' : ''}"
            type="button"
            data-action="job-filter"
            data-job-kind="${kind}"
          >${esc(label)}</button>
        `
        ).join('')}
      </div>
      <button class="btn sm" type="button" data-action="reload-jobs" style="margin-left:auto;">Tải lại danh sách</button>
    </div>
  `;

  const rows = jobs
    .map(
      (j) => `
      <tr>
        <td><code>${esc(j.job)}</code></td>
        <td class="nowrap">${esc(j.watch_slug || 'tất cả')}</td>
        <td>${jobStatusPill(j)}</td>
        <td class="nowrap muted">${esc(formatJobStats(j.stats))}</td>
        <td class="num">${esc(formatDuration(j.started_at, j.finished_at))}</td>
        <td class="date">${fmtDateHtml(j.started_at)}</td>
        ${anyError ? `<td class="muted">${esc(j.error || '')}</td>` : ''}
      </tr>
    `
    )
    .join('');

  return `
    <div class="card table-wrap">
      <div class="section-bar" style="margin-top:0;">
        <h2 class="section-title">Lịch sử Job (${jobs.length})</h2>
      </div>
      ${filterHtml}
      <table class="stack-md">
        <thead>
          <tr>
            <th>Loại job</th>
            <th>Watch</th>
            <th>Trạng thái</th>
            <th>Thống kê</th>
            <th class="num">Thời lượng</th>
            <th>Bắt đầu</th>
            ${anyError ? '<th>Lỗi</th>' : ''}
          </tr>
        </thead>
        <tbody>
          ${rows || `<tr><td colspan="${anyError ? 7 : 6}" class="muted">Chưa có job nào khớp bộ lọc.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

export function renderScoutScreen() {
  const box = document.getElementById('tab-scout');
  if (!box) return;
  const subtab = state.scoutSubtab || 'watches';
  let content = '';
  if (subtab === 'niche-scout') {
    content = renderNicheScoutSubtab();
  } else if (subtab === 'jobs') {
    content = renderJobsSubtab();
  } else {
    content = renderWatchesSubtab();
  }
  box.innerHTML = renderSubtabs() + content;
  labelTables(box);
}

export async function loadScoutJobs({ force = false } = {}) {
  const box = document.getElementById('tab-scout');
  if (!force && isFresh('jobs')) {
    renderScoutScreen();
    return;
  }
  const seq = nextSeq('jobs');
  if (box && state.scoutSubtab === 'jobs' && !state.jobs.length) {
    box.innerHTML = renderSubtabs() + renderSkeleton(3);
  }
  try {
    const jobs = await api('/api/jobs?limit=20', {
      timeoutMs: TIMEOUTS.READ,
      abortKey: 'scout-jobs',
    });
    if (!isCurrentSeq('jobs', seq)) return;
    state.jobs = Array.isArray(jobs) ? jobs : [];
    markLoaded('jobs');
    renderScoutScreen();
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('jobs', seq)) return;
    toast(`Lỗi tải lịch sử job: ${err && err.message ? err.message : String(err)}`);
    renderScoutScreen();
  }
}

export async function loadScoutScreen({ force = false } = {}) {
  if (state.scoutSubtab === 'jobs') {
    await loadScoutJobs({ force });
  } else {
    renderScoutScreen();
  }
}

export async function setScoutSubtab(subtab) {
  const allowed = ['watches', 'niche-scout', 'jobs'];
  state.scoutSubtab = allowed.includes(subtab) ? subtab : 'watches';
  renderScoutScreen();
  if (state.scoutSubtab === 'jobs') {
    await loadScoutJobs();
  }
}

export async function runScoutAction(mode, refresh, btn) {
  const targetMode = mode === 'broad' ? 'broad' : 'blue-ocean';
  return withBusy('scout', btn, async () => {
    toast(
      refresh
        ? `Đang quét lại trực tiếp (${targetMode})...`
        : `Đang tải kết quả ${targetMode} scout...`
    );
    try {
      const qs = `mode=${encodeURIComponent(targetMode)}${refresh ? '&refresh=true' : ''}`;
      state.scoutResults = await api(`/api/jobs/scout?${qs}`, {
        method: 'POST',
        timeoutMs: TIMEOUTS.SCOUT,
      });
      state.scoutSubtab = 'niche-scout';
      renderScoutScreen();
      toast(
        state.scoutResults.cached
          ? 'Đã tải kết quả Niche Scout từ cache 24h'
          : 'Hoàn tất quét Niche Scout!'
      );
    } catch (err) {
      toast(`Lỗi Niche Scout: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

export async function toggleWatchActiveAction(slug, nextActive, btn, { onChanged } = {}) {
  if (!slug) return;
  return withBusy(`watch-toggle:${slug}`, btn, async () => {
    try {
      await api(`/api/watches/${encodeURIComponent(slug)}`, {
        method: 'PATCH',
        timeoutMs: TIMEOUTS.WRITE,
        body: { active: nextActive },
      });
      toast(nextActive ? `Đã bật lại Watch ${slug}` : `Đã tạm dừng Watch ${slug}`);
      if (typeof onChanged === 'function') await onChanged();
    } catch (err) {
      toast(`Lỗi cập nhật trạng thái Watch: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

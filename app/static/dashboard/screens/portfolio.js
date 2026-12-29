/* Screen 4 — Portfolio FinOps (14-Day Validation Experiments, FinOps Health & Postmortems). */

import { api, TIMEOUTS } from '../api.js';
import { state, isFresh, markLoaded, nextSeq, isCurrentSeq } from '../state.js';
import { esc, labelTables, renderSkeleton, withBusy, toast } from '../ui.js';

const MIN_VISITORS = 500;

function formatPct(num, denom) {
  if (!denom || denom <= 0) return '0.0%';
  return `${((num / denom) * 100).toFixed(1)}%`;
}

function segmentTargets(segment) {
  return String(segment || '').toLowerCase() === 'b2b'
    ? 'Mục tiêu B2B: CTR ≥ 8%, Ý định ≥ 3%, Presell ≥ 1.5% (hoặc ≥ 3 đơn)'
    : 'Mục tiêu B2C: CTR ≥ 15%, Ý định ≥ 6%, Presell ≥ 1.0% (hoặc ≥ 5 đơn)';
}

export function renderPortfolioScreen() {
  const box = document.getElementById('tab-portfolio');
  if (!box) return;

  const finops = state.finops || { configured: false, snapshots: [] };
  const snapshots = Array.isArray(finops.snapshots) ? finops.snapshots : [];

  const expRows = (state.experiments || [])
    .map((e) => {
      const v = Number(e.unique_visitors || 0);
      const pct = Math.max(0, Math.min(100, Math.round((v / MIN_VISITORS) * 100)));
      const ctr = formatPct(Number(e.cta_clicks || 0), v);
      const intent = formatPct(Number(e.intent_conversions || 0), v);
      const presell = formatPct(Number(e.paid_orders || 0), v);
      const rev = Number(e.revenue_usd || 0);
      const barTone = pct >= 100 ? 'ok' : pct >= 50 ? 'warn' : 'info';

      return `
        <tr>
          <td>
            <div><code>${esc(e.experiment_id)}</code></div>
            <div class="muted" style="font-size:12px;">${esc(e.watch_slug)} / ${esc(e.cluster_slug)}</div>
          </td>
          <td class="nowrap"><b>${esc(e.app_id)}</b></td>
          <td class="nowrap" title="${esc(segmentTargets(e.segment))}">
            ${esc((e.segment || '').toUpperCase())} / ${esc((e.market || '').toUpperCase())}
            <div class="muted" style="font-size:11.5px;">${Number(e.window_days || 14)} ngày</div>
          </td>
          <td>
            <div class="progress-cell">
              <span class="num">${v} / ${MIN_VISITORS} (${pct}%)</span>
              <div class="progress-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="Tiến độ mẫu truy cập">
                <div class="progress-fill ${barTone}" style="width:${pct}%"></div>
              </div>
            </div>
          </td>
          <td class="num" title="${esc(segmentTargets(e.segment))}">${ctr}</td>
          <td class="num" title="${esc(segmentTargets(e.segment))}">${intent}</td>
          <td class="num">
            ${Number(e.paid_orders || 0)} (${presell})
            ${rev > 0 ? `<div class="muted" style="font-size:11.5px;">$${rev.toFixed(2)}</div>` : ''}
          </td>
          <td><span class="pill ${esc((e.status || '').toLowerCase())}">${esc((e.status || 'VALIDATING').toUpperCase())}</span></td>
          <td class="col-actions">
            <div class="cell-actions">
              <button class="btn sm" type="button" data-action="edit-experiment" data-experiment-id="${esc(e.experiment_id)}">Sửa số liệu</button>
              <button class="btn sm primary" type="button" data-action="evaluate-experiment" data-experiment-id="${esc(e.experiment_id)}">Đánh giá</button>
              <button
                class="btn sm"
                type="button"
                data-action="open-postmortem"
                data-app-id="${esc(e.app_id)}"
                data-experiment-id="${esc(e.experiment_id)}"
                data-watch-slug="${esc(e.watch_slug)}"
                data-cluster-slug="${esc(e.cluster_slug)}"
              >Ghi bài học</button>
            </div>
          </td>
        </tr>
      `;
    })
    .join('');

  const finopsRows = snapshots
    .map(
      (s) => `
      <tr>
        <td><b>${esc(s.app_id)}</b></td>
        <td><span class="pill ${esc((s.status || '').toLowerCase())}">${esc(s.status)}</span></td>
        <td class="num">${Number(s.paid_orders_count || 0)}</td>
        <td class="num">$${Number(s.net_revenue_usd || 0).toFixed(2)}</td>
        <td class="num">$${Number(s.ai_cost_usd || 0).toFixed(2)}</td>
        <td class="num">${Number(s.gross_margin_pct || 0).toFixed(1)}%</td>
        <td class="num">${Number(s.override_rate_pct || 0).toFixed(1)}%</td>
        <td class="num">${Number(s.share_rate_pct || 0).toFixed(1)}%</td>
        <td class="num">${Number(s.tfvc_median_sec || 0).toFixed(1)}s</td>
        <td class="num">$${Number(s.cpao_usd || 0).toFixed(4)}</td>
      </tr>
    `
    )
    .join('');

  const pmRows = (state.postmortems || [])
    .map(
      (p) => `
      <tr>
        <td><b>${esc(p.app_id)}</b></td>
        <td><span class="pill ${esc((p.outcome || '').toLowerCase())}">${esc((p.outcome || '').toUpperCase())}</span></td>
        <td><code>${esc(p.watch_slug)} / ${esc(p.cluster_slug)}</code></td>
        <td>${esc(p.primary_failure_or_win_reason)}</td>
        <td class="muted">${esc((p.lessons || []).join(' · '))}</td>
      </tr>
    `
    )
    .join('');

  const connectionLabel = finops.configured
    ? `Đã kết nối ${[
        finops.posthog_configured ? 'PostHog' : '',
        finops.supabase_configured ? 'Supabase' : '',
      ]
        .filter(Boolean)
        .join(' + ') || 'PostHog/Supabase'}`
    : 'Chưa kết nối PostHog/Supabase — có thể nhập số liệu thủ công';

  box.innerHTML = `
    <div class="card toolbar-card">
      <span class="pill ${finops.configured ? 'ok' : 'warn'}">${esc(connectionLabel)}</span>
      <div class="toolbar-actions">
        <button class="btn sm" type="button" data-action="open-experiment">+ Tạo thí nghiệm</button>
        <button class="btn sm" type="button" data-action="open-postmortem">+ Ghi bài học</button>
        <button class="btn sm" type="button" data-action="open-finops-manual">Nhập số liệu thủ công</button>
        <button class="btn sm primary" type="button" data-action="evaluate-finops">Đánh giá FinOps</button>
      </div>
    </div>

    <div class="card table-wrap">
      <h2 class="section-title">Thí nghiệm kiểm chứng 14 ngày</h2>
      <table class="stack-md">
        <thead>
          <tr>
            <th>Thí nghiệm</th>
            <th>Ứng dụng</th>
            <th>Phân khúc</th>
            <th>Tiến độ mẫu (500)</th>
            <th class="num" title="Tỷ lệ bấm nút kêu gọi hành động">CTR</th>
            <th class="num" title="Tỷ lệ để lại ý định mua / đăng ký">Ý định</th>
            <th class="num" title="Đơn trả tiền &amp; tỷ lệ presell">Đơn / Presell</th>
            <th>Trạng thái</th>
            <th class="col-actions">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          ${expRows || '<tr><td colspan="9" class="muted">Chưa có thí nghiệm kiểm chứng nào. Bấm “+ Tạo thí nghiệm” hoặc tạo trực tiếp từ Ngăn kéo Chi tiết Cụm.</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="card table-wrap">
      <h2 class="section-title">Sức khỏe tài chính (FinOps)</h2>
      <table class="stack-md">
        <thead>
          <tr>
            <th>Ứng dụng</th>
            <th>Trạng thái</th>
            <th class="num">Đơn trả tiền</th>
            <th class="num">Doanh thu ròng</th>
            <th class="num">Chi phí AI</th>
            <th class="num">Biên lãi gộp</th>
            <th class="num" title="Tỷ lệ người dùng sửa lại kết quả AI">Tỷ lệ sửa AI</th>
            <th class="num" title="Tỷ lệ người dùng chia sẻ / xuất kết quả">Tỷ lệ chia sẻ</th>
            <th class="num" title="Thời gian đạt giá trị đầu tiên (trung vị, giây)">TFVC</th>
            <th class="num" title="Chi phí AI trên mỗi hành động thành công">CPAO</th>
          </tr>
        </thead>
        <tbody>
          ${finopsRows || '<tr><td colspan="10" class="muted">Chưa có snapshot FinOps. Bấm “Nhập số liệu thủ công” hoặc “Đánh giá FinOps” sau khi cấu hình PostHog/Supabase.</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="card table-wrap">
      <h2 class="section-title">Bài học ra mắt (Postmortem)</h2>
      <table class="stack-md">
        <thead>
          <tr>
            <th>Ứng dụng</th>
            <th>Kết cục</th>
            <th>Watch / Cụm</th>
            <th>Lý do chính</th>
            <th>Bài học rút ra</th>
          </tr>
        </thead>
        <tbody>
          ${pmRows || '<tr><td colspan="5" class="muted">Chưa có bài học nào. Ghi lại khi chốt Scale / Kill / Pivot để hệ thống học hiệu chỉnh trọng số.</td></tr>'}
        </tbody>
      </table>
    </div>
  `;

  labelTables(box);
}

export async function loadPortfolioScreen({ force = false } = {}) {
  const box = document.getElementById('tab-portfolio');
  if (!force && isFresh('portfolio')) {
    renderPortfolioScreen();
    return;
  }

  const seq = nextSeq('portfolio');
  if (box) box.innerHTML = renderSkeleton(3);

  try {
    const [experiments, finops, postmortems] = await Promise.all([
      api('/api/governance/experiments', {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'portfolio-exps',
      }),
      api('/api/governance/finops', {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'portfolio-finops',
      }),
      api('/api/governance/postmortems', {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'portfolio-pms',
      }),
    ]);
    if (!isCurrentSeq('portfolio', seq)) return;

    state.experiments = Array.isArray(experiments) ? experiments : [];
    state.finops = finops || { configured: false, snapshots: [] };
    state.postmortems = Array.isArray(postmortems) ? postmortems : [];
    markLoaded('portfolio');
    renderPortfolioScreen();
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('portfolio', seq)) return;
    toast(`Lỗi tải dữ liệu Portfolio: ${err && err.message ? err.message : String(err)}`);
    if (box) {
      box.innerHTML = `
        <div class="card empty-state">
          <div>Không tải được dữ liệu Portfolio FinOps: ${esc(err && err.message ? err.message : String(err))}</div>
          <button class="btn sm" type="button" data-action="refresh">Thử lại</button>
        </div>
      `;
    }
  }
}

export async function evaluateExperimentAction(experimentId, btn, { onEvaluated } = {}) {
  if (!experimentId) return;
  return withBusy(`evaluate-exp:${experimentId}`, btn, async () => {
    try {
      const res = await api(
        `/api/governance/experiments/${encodeURIComponent(experimentId)}/evaluate`,
        { method: 'POST', timeoutMs: TIMEOUTS.WRITE }
      );
      const status = (res?.decision?.status || '').toUpperCase();
      const reasons = (res?.decision?.reasons || []).join(', ');
      toast(`Thí nghiệm ${experimentId}: ${status}${reasons ? ` (${reasons})` : ''}`);
      if (typeof onEvaluated === 'function') await onEvaluated();
    } catch (err) {
      toast(`Lỗi đánh giá thí nghiệm: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

export async function triggerFinopsEvaluateAction(btn, { onEvaluated } = {}) {
  return withBusy('finops-evaluate', btn, async () => {
    try {
      const res = await api('/api/governance/finops/evaluate', {
        method: 'POST',
        timeoutMs: TIMEOUTS.FINOPS,
        body: {},
      });
      if (res && res.status === 'unconfigured') {
        toast('Chưa cấu hình PostHog/Supabase — hãy dùng nút “Nhập số liệu thủ công”');
      } else {
        const count = Array.isArray(res?.snapshots) ? res.snapshots.length : 0;
        toast(`Đã đánh giá FinOps cho ${count} ứng dụng`);
      }
      if (typeof onEvaluated === 'function') await onEvaluated();
    } catch (err) {
      toast(`Lỗi đánh giá FinOps: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

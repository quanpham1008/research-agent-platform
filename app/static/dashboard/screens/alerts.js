/* Screen 5 — Cảnh báo & Quota (quota progress bars, scope/unack filters & all 10 alert kinds). */

import { api, TIMEOUTS } from '../api.js';
import { state, isFresh, markLoaded, nextSeq, isCurrentSeq } from '../state.js';
import { alertMeta, scopedAlerts } from '../logic.js';
import { esc, codeSpans, fmtDate, labelTables, renderSkeleton, withBusy, toast } from '../ui.js';

const ALERT_PAGE = 20;

const KNOWN_QUOTA_LIMITS = {
  youtube: 10000,
  github: 5000,
  web: 1000,
  reddit: 500,
  bilibili: 200,
};

function quotaStatusAndPct(q) {
  const used = Number(q.units_used || 0);
  const limit = Number(q.limit || KNOWN_QUOTA_LIMITS[q.connector] || 0);
  if (q.exhausted) {
    return { pct: 100, limit, tone: 'danger', label: 'Hết quota' };
  }
  if (limit > 0) {
    const pct = Math.max(0, Math.min(100, Math.round((used / limit) * 100)));
    if (pct >= 100) return { pct: 100, limit, tone: 'danger', label: 'Hết quota' };
    if (pct >= 80) return { pct, limit, tone: 'warn', label: 'Gần chạm trần' };
    return { pct, limit, tone: 'ok', label: 'Ổn định' };
  }
  return { pct: used > 0 ? 15 : 0, limit: 0, tone: 'ok', label: 'Ổn định' };
}

export function renderAlertsScreen() {
  const box = document.getElementById('tab-alerts');
  if (!box) return;

  const quotaRows = (state.quotas || [])
    .map((q) => {
      const { pct, limit, tone, label } = quotaStatusAndPct(q);
      const unitSuffix = q.unit ? ` ${q.unit}` : '';
      const usageText =
        limit > 0
          ? `${Number(q.units_used || 0)} / ${limit}${unitSuffix} (${pct}%)`
          : `${Number(q.units_used || 0)}${unitSuffix} (không giới hạn cứng)`;
      return `
        <tr>
          <td><code>${esc(q.connector)}</code></td>
          <td class="nowrap">${esc(q.period)}</td>
          <td>
            <div class="progress-cell">
              <span class="num">${esc(usageText)}</span>
              <div class="progress-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="Tỷ lệ quota ${esc(q.connector)}">
                <div class="progress-fill ${tone}" style="width:${pct}%"></div>
              </div>
            </div>
          </td>
          <td class="num">${Number(q.calls || 0)}</td>
          <td><span class="pill ${tone}">${esc(label)}</span></td>
        </tr>
      `;
    })
    .join('');

  const scoped = scopedAlerts(state.alerts, state.alertScope, state.selectedSlug);
  const unreadCount = scoped.filter((a) => !a.acknowledged).length;
  const filtered = (state.alertOnlyUnacked ? scoped.filter((a) => !a.acknowledged) : scoped)
    .slice()
    .sort((a, b) => Number(Boolean(a.acknowledged)) - Number(Boolean(b.acknowledged)));
  const limit = state.alertLimit || ALERT_PAGE;
  const shown = filtered.slice(0, limit);

  const alertsHtml = shown.length
    ? shown
        .map((a) => {
          const meta = alertMeta(a.kind, a.severity);
          const created = a.created_at ? fmtDate(a.created_at) : '';
          return `
            <article class="card alert-card${a.acknowledged ? ' is-ack' : ''}">
              <div class="alert-head">
                <span class="pill ${esc(meta.tone)}">${esc(meta.label)}</span>
                ${state.alertScope === 'all' && a.watch_slug ? `<span class="pill">${esc(a.watch_slug)}</span>` : ''}
                ${!a.watch_slug ? '<span class="pill info">Hệ thống</span>' : ''}
                ${a.acknowledged ? '<span class="pill">Đã xem</span>' : ''}
                <span class="alert-title">${codeSpans(a.title)}</span>
                ${
                  !a.acknowledged && a._id
                    ? `<button class="btn sm" type="button" data-action="ack-alert" data-alert-id="${esc(a._id)}">Đánh dấu đã xem</button>`
                    : ''
                }
              </div>
              <div class="muted alert-msg">${codeSpans(a.message)}</div>
              ${created ? `<div class="muted" style="font-size:12px;margin-top:6px;">${esc(created)}</div>` : ''}
            </article>
          `;
        })
        .join('')
    : `<div class="card muted">Không có cảnh báo nào khớp bộ lọc hiện tại (${
        state.alertScope === 'all' ? 'tất cả watch' : 'watch đang chọn'
      }).</div>`;

  box.innerHTML = `
    <div class="card table-wrap">
      <h2 class="section-title">Quota theo kỳ hiện tại</h2>
      <table>
        <thead>
          <tr>
            <th>Connector</th>
            <th>Kỳ</th>
            <th>Mức sử dụng</th>
            <th class="num">Lượt gọi</th>
            <th>Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          ${quotaRows || '<tr><td colspan="5" class="muted">Kỳ này chưa connector nào dùng quota.</td></tr>'}
        </tbody>
      </table>
    </div>

    <div class="section-bar">
      <h2 class="section-title">Cảnh báo <span class="muted">· ${unreadCount} chưa xem / ${scoped.length}</span></h2>
      <div class="toolbar-actions">
        <div class="segmented" role="group" aria-label="Phạm vi cảnh báo">
          <button type="button" class="btn sm ${state.alertScope !== 'all' ? 'selected-ok' : ''}" data-action="alert-scope" data-scope="watch">Watch đang chọn</button>
          <button type="button" class="btn sm ${state.alertScope === 'all' ? 'selected-ok' : ''}" data-action="alert-scope" data-scope="all">Tất cả watch</button>
        </div>
        <div class="segmented" role="group" aria-label="Trạng thái xem">
          <button type="button" class="btn sm ${state.alertOnlyUnacked ? 'selected-ok' : ''}" data-action="alert-unacked" data-only="true">Chưa xem</button>
          <button type="button" class="btn sm ${!state.alertOnlyUnacked ? 'selected-ok' : ''}" data-action="alert-unacked" data-only="false">Tất cả</button>
        </div>
      </div>
    </div>

    ${alertsHtml}
    ${
      filtered.length > shown.length
        ? `<button class="btn" type="button" data-action="alert-more">Xem thêm ${Math.min(ALERT_PAGE, filtered.length - shown.length)} cảnh báo</button>`
        : ''
    }
  `;

  labelTables(box);
}

export async function loadAlertsScreen({ force = false } = {}) {
  const box = document.getElementById('tab-alerts');
  if (!force && isFresh('alerts')) {
    renderAlertsScreen();
    return;
  }

  const seq = nextSeq('alerts');
  if (box) box.innerHTML = renderSkeleton(3);

  try {
    const [alerts, quotas] = await Promise.all([
      api('/api/alerts?limit=200', {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'alerts-load',
      }),
      api('/api/quota', {
        timeoutMs: TIMEOUTS.READ,
        abortKey: 'quota-load',
      }),
    ]);
    if (!isCurrentSeq('alerts', seq)) return;

    state.alerts = Array.isArray(alerts) ? alerts : [];
    state.quotas = Array.isArray(quotas) ? quotas : [];
    markLoaded('alerts');
    renderAlertsScreen();
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('alerts', seq)) return;
    toast(`Lỗi tải cảnh báo & quota: ${err && err.message ? err.message : String(err)}`);
    if (box) {
      box.innerHTML = `
        <div class="card empty-state">
          <div>Không tải được cảnh báo &amp; quota: ${esc(err && err.message ? err.message : String(err))}</div>
          <button class="btn sm" type="button" data-action="refresh">Thử lại</button>
        </div>
      `;
    }
  }
}

export async function ackAlertAction(id, btn, { onAcknowledged } = {}) {
  if (!id) return;
  return withBusy(`ack:${id}`, btn, async () => {
    try {
      await api(`/api/alerts/${encodeURIComponent(id)}/ack`, {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
      });
      const target = (state.alerts || []).find((a) => a && a._id === id);
      if (target && !target.acknowledged) {
        target.acknowledged = true;
        if (state.alertsSummary && typeof state.alertsSummary === 'object') {
          state.alertsSummary.unacknowledged_total = Math.max(
            0,
            Number(state.alertsSummary.unacknowledged_total || 0) - 1
          );
          if (target.watch_slug) {
            const byWatch = state.alertsSummary.unacknowledged_by_watch || {};
            byWatch[target.watch_slug] = Math.max(
              0,
              Number(byWatch[target.watch_slug] || 0) - 1
            );
            state.alertsSummary.unacknowledged_by_watch = byWatch;
          } else {
            state.alertsSummary.unacknowledged_global = Math.max(
              0,
              Number(state.alertsSummary.unacknowledged_global || 0) - 1
            );
          }
        }
      } else if (target) {
        target.acknowledged = true;
      }
      renderAlertsScreen();
      toast('Đã đánh dấu cảnh báo là đã xem');
      if (typeof onAcknowledged === 'function') await onAcknowledged();
    } catch (err) {
      toast(`Lỗi xác nhận cảnh báo: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

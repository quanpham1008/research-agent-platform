/* Screen 6 — Trọng số & Hệ thống (5 weight progress bars, P0-1 live calibrate gate & dynamic retention cleanup). */

import { api, TIMEOUTS } from '../api.js';
import { state } from '../state.js';
import { computeCalibrateReadiness } from '../logic.js';
import { esc, fmtDate, withBusy, toast } from '../ui.js';

const WEIGHT_AXES = [
  ['odi', 'ODI', 'Mức độ nghiêm trọng và khoảng trống chưa được giải quyết của nỗi đau.'],
  ['wtp', 'WTP', 'Tín hiệu sẵn sàng trả tiền (nhắc giá, phàn nàn paywall, tìm giải pháp thay thế).'],
  ['freq', 'Tần suất', 'Mức độ lặp lại thường xuyên, số tác giả duy nhất và độ phủ đa nền tảng.'],
  ['trend', 'Xu hướng', 'Đà tăng trưởng mentions theo tuần và độ bền vững qua nhiều tuần.'],
  ['feasibility', 'Khả thi', 'Khả năng xây dựng nhanh gọn và kiểm chứng trong phạm vi đội ngũ nhỏ.'],
];

export function renderWeightsScreen() {
  const box = document.getElementById('weights-box');
  if (box) {
    const cal = state.calibration;
    if (!cal || !cal.weights) {
      box.innerHTML = '<div class="muted">Không có dữ liệu trọng số hiệu chỉnh.</div>';
    } else {
      const w = cal.weights;
      const updated = cal.created_at ? ` · cập nhật ${esc(fmtDate(cal.created_at))}` : '';
      box.innerHTML = `
        <div class="meta-row" style="margin-top:0;">
          <span class="pill info">${esc(cal.method || 'default_prior')}</span>
          <span class="muted">${Number(cal.sample_count || 0)} mẫu đã học${updated}</span>
        </div>
        <div class="weights-bars">
          ${WEIGHT_AXES.map(([key, label, desc]) => {
            const val = Number(w[key] ?? 0);
            const pct = Math.max(0, Math.min(100, val * 100));
            return `
              <div class="weight-row">
                <div class="weight-head">
                  <b>${esc(label)}</b>
                  <span class="num"><b>${pct.toFixed(1)}%</b></span>
                </div>
                <div class="progress-track" role="progressbar" aria-valuenow="${Math.round(pct)}" aria-valuemin="0" aria-valuemax="100" aria-label="Trọng số ${esc(label)}">
                  <div class="progress-fill" style="width:${pct.toFixed(1)}%"></div>
                </div>
                <div class="weight-desc">${esc(desc)}</div>
              </div>
            `;
          }).join('')}
        </div>
      `;
    }
  }

  const btn = document.getElementById('btn-calibrate');
  const hint = document.getElementById('calibrate-hint');
  if (btn && hint) {
    const r = computeCalibrateReadiness(
      state.calibrationReadiness,
      state.reviewsByKey,
      state.postmortems
    );
    btn.disabled = !r.ready;
    const breakdown = `Đang có ${r.positiveCount} mẫu tích cực (${r.reviewApprove} Approve + ${r.postmortemScale} Scale), ${r.negativeCount} mẫu tiêu cực (${r.reviewReject} Reject + ${r.postmortemKill} Kill).`;
    if (r.ready) {
      hint.textContent = `Sẵn sàng hiệu chỉnh (${r.totalDecisive}/${r.minRequired} mẫu quyết định) — ${breakdown}`;
    } else {
      hint.textContent = `Cần ≥ ${r.minRequired} mẫu quyết định có cả tích cực lẫn tiêu cực (${r.totalDecisive}/${r.minRequired}) — ${breakdown}`;
    }
  }

  const days = Number(state.retentionDays || 180);
  const cleanupDesc = document.getElementById('cleanup-desc');
  if (cleanupDesc) {
    cleanupDesc.textContent = `Xoá vĩnh viễn văn bản gốc cũ hơn ${days} ngày; số liệu tổng hợp và trích dẫn cụm vẫn được giữ lại.`;
  }
  const cleanupBtn = document.getElementById('btn-cleanup');
  if (cleanupBtn) {
    cleanupBtn.textContent = `Dọn raw text > ${days} ngày`;
  }
}

export async function runCalibrateAction(btn, { onCalibrated } = {}) {
  return withBusy('calibrate', btn, async () => {
    try {
      const cal = await api('/api/reviews/calibrate', {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
      });
      state.calibration = cal;
      renderWeightsScreen();
      toast(`Hiệu chỉnh xong (${cal.method}, ${cal.sample_count} mẫu quyết định)`);
      if (typeof onCalibrated === 'function') await onCalibrated();
    } catch (err) {
      toast(`Lỗi hiệu chỉnh trọng số: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

export async function triggerCleanupAction(btn, { onScheduled } = {}) {
  const days = Number(state.retentionDays || 180);
  if (!window.confirm(`Xoá vĩnh viễn văn bản gốc cũ hơn ${days} ngày? Số liệu tổng hợp vẫn được giữ lại.`)) {
    return;
  }
  return withBusy('cleanup', btn, async () => {
    try {
      await api('/api/jobs/cleanup', {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
      });
      toast(`Đã lên lịch dọn raw text quá ${days} ngày`);
      if (typeof onScheduled === 'function') await onScheduled();
    } catch (err) {
      toast(`Lỗi dọn dữ liệu: ${err && err.message ? err.message : String(err)}`);
    }
  });
}

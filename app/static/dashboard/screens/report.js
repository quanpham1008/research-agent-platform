/* Screen 3 — Báo cáo Discovery (3-state loader, auto-TOC from h2 headings & .md download). */

import { api, TIMEOUTS } from '../api.js';
import { state, isFresh, markLoaded, nextSeq, isCurrentSeq } from '../state.js';
import { esc, fmtDate, renderSkeleton, toast } from '../ui.js';

function buildTocAndAttachIds(cardEl) {
  const prose = cardEl.querySelector('.prose');
  const tocSlot = cardEl.querySelector('[data-toc-slot]');
  if (!prose || !tocSlot) return;

  const headings = [...prose.querySelectorAll('h2')];
  if (!headings.length) {
    tocSlot.hidden = true;
    return;
  }

  const chips = headings.map((h, i) => {
    const id = `report-sec-${i}`;
    h.id = id;
    const text = (h.textContent || '').trim();
    return `<button class="toc-chip" type="button" data-action="scroll-to-heading" data-target="${id}">${esc(text)}</button>`;
  });

  tocSlot.hidden = false;
  tocSlot.innerHTML = `<div class="toc-bar" role="navigation" aria-label="Mục lục báo cáo">${chips.join('')}</div>`;
}

export function renderReportScreen() {
  const box = document.getElementById('tab-report');
  if (!box) return;

  if (!state.selectedSlug) {
    box.innerHTML = '<div class="card muted">Chưa chọn Watch. Hãy chọn Watch trên thanh trên cùng.</div>';
    return;
  }

  const entry = state.reportByWatch[state.selectedSlug];
  if (!entry) {
    box.innerHTML = renderSkeleton(4);
    return;
  }

  if (entry.status === 'empty') {
    box.innerHTML = `
      <div class="card empty-state">
        <div>Chưa có báo cáo Discovery cho <b>${esc(state.selectedSlug)}</b>. Chạy Phân tích để tổng hợp đối thủ, persona và bảng xếp hạng cơ hội.</div>
        <button class="btn primary sm" type="button" data-action="job" data-kind="analyze">Chạy Phân tích ngay</button>
      </div>
    `;
    return;
  }

  if (entry.status === 'error') {
    box.innerHTML = `
      <div class="card empty-state">
        <div><b>Không tải được báo cáo:</b> ${esc(entry.error || 'Lỗi không xác định')}</div>
        <button class="btn sm" type="button" data-action="retry-report">Thử lại</button>
      </div>
    `;
    return;
  }

  const rep = entry.data;
  box.innerHTML = `
    <div class="card" id="report-card">
      <div class="toolbar-card" style="margin-bottom:12px;">
        <div class="meta-row" style="margin:0;">
          <span>Tạo lúc <b>${esc(fmtDate(rep.generated_at))}</b></span>
          <span class="pill info">${esc(rep.extraction_mode || 'deterministic')}</span>
          <span>
            <b class="num">${Number(rep.total_items || 0)}</b> bản ghi ·
            <b class="num">${Number(rep.pain_signal_count || 0)}</b> tín hiệu nỗi đau ·
            <b class="num">${Number(rep.opportunity_count || 0)}</b> cơ hội
          </span>
        </div>
        <button class="btn sm" type="button" data-action="download-report">Tải file .md</button>
      </div>
      <div data-toc-slot hidden></div>
      <div class="prose">${rep.html || `<pre class="md">${esc(rep.markdown || '')}</pre>`}</div>
    </div>
  `;

  const cardEl = document.getElementById('report-card');
  if (cardEl) buildTocAndAttachIds(cardEl);
}

export async function loadReportScreen({ force = false } = {}) {
  const box = document.getElementById('tab-report');
  const slug = state.selectedSlug;
  if (!slug) {
    renderReportScreen();
    return;
  }

  const cacheKey = `report:${slug}`;
  if (!force && isFresh(cacheKey) && state.reportByWatch[slug]) {
    renderReportScreen();
    return;
  }

  const seq = nextSeq('report');
  if (box) box.innerHTML = renderSkeleton(4);

  try {
    const rep = await api(`/api/watches/${encodeURIComponent(slug)}/report`, {
      timeoutMs: TIMEOUTS.READ,
      abortKey: 'report-load',
    });
    if (!isCurrentSeq('report', seq)) return;
    state.reportByWatch[slug] = { status: 'ok', data: rep };
    markLoaded(cacheKey);
    renderReportScreen();
  } catch (err) {
    if (err && err.isAborted) return;
    if (!isCurrentSeq('report', seq)) return;
    if (err && err.status === 404) {
      state.reportByWatch[slug] = { status: 'empty' };
      markLoaded(cacheKey);
    } else {
      state.reportByWatch[slug] = {
        status: 'error',
        error: err && err.message ? err.message : String(err),
      };
    }
    renderReportScreen();
  }
}

export function downloadReportMarkdown() {
  const slug = state.selectedSlug;
  const entry = slug ? state.reportByWatch[slug] : null;
  const md = entry?.status === 'ok' ? entry.data?.markdown : '';
  if (!md) {
    toast('Chưa có nội dung Markdown để tải xuống');
    return;
  }
  const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `discovery-${slug}.md`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

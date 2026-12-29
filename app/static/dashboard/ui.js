/* Shared DOM helpers, busy guards, skeleton renderers, accessible modals & feedback. */

import { esc, codeSpans } from './logic.js';

export { esc, codeSpans };

const busyKeys = new Set();
const modalTriggers = new Map();
let modalsInitialized = false;
let toastTimer = null;

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ');

export function fmtDate(iso) {
  if (!iso) return '—';
  const raw = String(iso);
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : `${raw}Z`);
  if (Number.isNaN(d.getTime())) return raw;
  const pad = (n) => String(n).padStart(2, '0');
  const mins = Math.max(0, Math.round((Date.now() - d.getTime()) / 60000));
  const ago =
    mins < 1
      ? 'vừa xong'
      : mins < 60
        ? `${mins} phút trước`
        : mins < 1440
          ? `${Math.round(mins / 60)} giờ trước`
          : `${Math.round(mins / 1440)} ngày trước`;
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())} (${ago})`;
}

export function fmtDateHtml(iso) {
  const formatted = fmtDate(iso);
  const m = formatted.match(/^(.*) \((.*)\)$/);
  if (!m) return `<span class="date-val">${esc(formatted)}</span>`;
  return `<span class="date-val">${esc(m[1])} <span class="ago">(${esc(m[2])})</span></span>`;
}

export function labelTables(root) {
  if (!root || !root.querySelectorAll) return;
  root.querySelectorAll('table').forEach((table) => {
    table.classList.add('stack-sm');
    const heads = [...table.querySelectorAll('thead th')].map((th) => th.textContent.trim());
    table.querySelectorAll('tbody tr').forEach((tr) => {
      [...tr.children].forEach((td, i) => {
        if (!td.hasAttribute('colspan')) td.dataset.label = heads[i] || '';
      });
    });
  });
}

export async function withBusy(key, btn, fn) {
  if (busyKeys.has(key)) {
    toast('Đang xử lý, vui lòng đợi...');
    return undefined;
  }
  busyKeys.add(key);
  const prevDisabled = btn ? btn.disabled : false;
  if (btn) {
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
  }
  try {
    return await fn();
  } finally {
    busyKeys.delete(key);
    if (btn && btn.isConnected) {
      btn.disabled = prevDisabled;
      btn.removeAttribute('aria-busy');
    }
  }
}

export function renderSkeleton(rows = 3) {
  const count = Math.max(1, Number(rows) || 3);
  const cards = [];
  for (let i = 0; i < count; i += 1) {
    cards.push(
      '<div class="skeleton-card" aria-busy="true" aria-label="Đang tải dữ liệu">' +
        '<div class="skeleton skeleton-line medium"></div>' +
        '<div class="skeleton skeleton-line"></div>' +
        '<div class="skeleton skeleton-line short"></div>' +
      '</div>'
    );
  }
  return cards.join('');
}

function getTopOpenModal() {
  const open = document.querySelectorAll('.modal-backdrop.open');
  return open.length ? open[open.length - 1] : null;
}

function getFocusableElements(container) {
  if (!container) return [];
  return [...container.querySelectorAll(FOCUSABLE_SELECTOR)].filter((el) => {
    if (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true') return false;
    if (typeof getComputedStyle === 'function') {
      const style = getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
    }
    return el.getClientRects ? el.getClientRects().length > 0 : true;
  });
}

export function openModal(id, triggerEl) {
  const backdrop = typeof id === 'string' ? document.getElementById(id) : id;
  if (!backdrop) return;
  const trigger = triggerEl || document.activeElement;
  if (trigger && typeof trigger.focus === 'function') {
    modalTriggers.set(backdrop, trigger);
  }
  backdrop.classList.add('open');
  backdrop.setAttribute('aria-hidden', 'false');

  const dialog = backdrop.querySelector('[role="dialog"]') || backdrop.querySelector('.modal') || backdrop;
  const focusables = getFocusableElements(dialog);
  if (focusables.length) {
    focusables[0].focus();
  } else {
    if (!dialog.hasAttribute('tabindex')) dialog.setAttribute('tabindex', '-1');
    dialog.focus();
  }
}

export function closeModal(id) {
  const backdrop = id
    ? typeof id === 'string'
      ? document.getElementById(id)
      : id
    : getTopOpenModal();
  if (!backdrop || !backdrop.classList.contains('open')) return;

  backdrop.classList.remove('open');
  backdrop.setAttribute('aria-hidden', 'true');

  const trigger = modalTriggers.get(backdrop);
  modalTriggers.delete(backdrop);
  if (trigger && trigger.isConnected && typeof trigger.focus === 'function') {
    trigger.focus();
  }
}

export function initModals() {
  if (modalsInitialized) return;
  modalsInitialized = true;

  document.addEventListener('click', (event) => {
    const closeBtn = event.target.closest('[data-action="close-modal"]');
    if (closeBtn) {
      const targetId = closeBtn.dataset.modal;
      const backdrop = targetId
        ? document.getElementById(targetId)
        : closeBtn.closest('.modal-backdrop');
      if (backdrop) closeModal(backdrop);
      return;
    }
    if (
      event.target &&
      event.target.classList &&
      event.target.classList.contains('modal-backdrop') &&
      event.target.classList.contains('open')
    ) {
      closeModal(event.target);
    }
  });

  document.addEventListener('keydown', (event) => {
    const topBackdrop = getTopOpenModal();
    if (!topBackdrop) return;

    if (event.key === 'Escape') {
      if (window.GuideDrawer && typeof window.GuideDrawer.isOpen === 'function' && window.GuideDrawer.isOpen()) {
        return;
      }
      event.preventDefault();
      closeModal(topBackdrop);
      return;
    }

    if (event.key === 'Tab') {
      const dialog = topBackdrop.querySelector('[role="dialog"]') || topBackdrop.querySelector('.modal') || topBackdrop;
      const focusables = getFocusableElements(dialog);
      if (!focusables.length) {
        event.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey) {
        if (document.activeElement === first || !dialog.contains(document.activeElement)) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !dialog.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }
  });
}

export function toast(msg, durationMs = 3500) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = String(msg ?? '');
  el.style.display = 'block';
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.style.display = 'none';
  }, durationMs);
}

export function setErrorBanner(msg) {
  const el = document.getElementById('error-banner');
  if (!el) return;
  const text = String(msg || '');
  el.textContent = text;
  el.style.display = text ? 'block' : 'none';
}

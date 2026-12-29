/* GuideDrawer — right-side operating guide. Source of truth: research-agent-platform. Do not edit copies. */
(function () {
  const cache = new Map();
  let drawer, scrim, body, title, lastFocus, getCurrentScreen = () => null;

  function el(tag, attrs, text) {
    const e = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (text) e.textContent = text;
    return e;
  }

  function build() {
    scrim = el('div', { class: 'guide-scrim', hidden: '' });
    drawer = el('aside', { class: 'guide-drawer', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'guide-title', 'aria-hidden': 'true' });
    const header = el('header');
    title = el('h2', { id: 'guide-title' }, 'Hướng dẫn');
    const close = el('button', { class: 'btn sm', type: 'button', 'data-guide-close': '' }, 'Đóng');
    close.append(el('span', { class: 'kbd-hint muted' }, ' (Esc)'));
    header.append(title, close);
    body = el('div', { class: 'guide-body', tabindex: '-1' });
    const footer = el('footer');
    const all = el('button', { class: 'btn sm', type: 'button', 'data-guide-index': '' }, 'Tất cả hướng dẫn');
    footer.append(all);
    drawer.append(header, body, footer);
    document.body.append(scrim, drawer);
    scrim.addEventListener('click', close_);
    close.addEventListener('click', close_);
    all.addEventListener('click', showIndex);
    drawer.addEventListener('keydown', trapFocus);
  }

  async function fetchJson(url) {
    if (cache.has(url)) return cache.get(url);
    const res = await fetch(url, { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`${res.status}`);
    const data = await res.json();
    cache.set(url, data);
    return data;
  }

  function showError(msg) {
    body.replaceChildren(el('p', { class: 'muted' }, `Không tải được hướng dẫn (${msg}). Thử lại sau.`));
  }

  async function open(id) {
    document.dispatchEvent(new CustomEvent('guide-drawer:open'));
    if (!drawer) build();
    lastFocus = document.activeElement;
    scrim.hidden = false;
    document.documentElement.classList.add('drawer-open');
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    title.textContent = 'Hướng dẫn';
    body.replaceChildren(el('p', { class: 'muted' }, 'Đang tải…'));
    body.focus();
    try {
      const g = await fetchJson(`/api/guides/${encodeURIComponent(id)}`);
      title.textContent = g.title;
      body.innerHTML = g.html; // server-rendered with markdown-it html=False: raw HTML in guides is escaped
      foldAgentSection();
    } catch (e) {
      showError(e.message);
    }
  }

  // The "Dành cho agent" section is for automation; fold it so the human reader sees the operating steps first.
  function foldAgentSection() {
    const h = [...body.querySelectorAll('h2')].find((x) => x.textContent.trim() === 'Dành cho agent');
    if (!h) return;
    const details = el('details', { class: 'agent-section' });
    details.append(el('summary', {}, 'Dành cho agent (API)'));
    let n = h.nextSibling;
    while (n) { const next = n.nextSibling; details.append(n); n = next; }
    h.replaceWith(details);
  }

  async function showIndex() {
    try {
      const list = await fetchJson('/api/guides');
      title.textContent = 'Tất cả hướng dẫn';
      const ul = el('ul');
      list.forEach((g) => {
        const li = el('li');
        const b = el('button', { class: 'btn sm', type: 'button' }, g.title);
        b.addEventListener('click', () => open(g.id));
        li.append(b, el('p', { class: 'muted' }, g.summary));
        ul.append(li);
      });
      body.replaceChildren(ul);
    } catch (e) {
      showError(e.message);
    }
  }

  function close_() {
    if (!drawer || !drawer.classList.contains('open')) return;
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
    scrim.hidden = true;
    document.documentElement.classList.remove('drawer-open');
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function trapFocus(e) {
    if (e.key !== 'Tab') return;
    const f = drawer.querySelectorAll('button, [href], [tabindex]:not([tabindex="-1"])');
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  function isTyping(t) {
    return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
  }

  function attach(opts) {
    getCurrentScreen = (opts && opts.getCurrentScreen) || getCurrentScreen;
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && drawer && drawer.classList.contains('open')) { e.stopPropagation(); close_(); return; }
      if (e.key === '?' && !isTyping(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const id = getCurrentScreen();
        if (id) { e.preventDefault(); open(id); }
      }
    }, true);
    document.addEventListener('click', (e) => {
      const b = e.target.closest('[data-action="open-guide"]');
      if (b) open(b.dataset.guide || getCurrentScreen());
    });
  }

  window.GuideDrawer = { attach, open, close: close_, isOpen: () => !!(drawer && drawer.classList.contains('open')) };
})();

/* Research Desk ES module entrypoint: bootstrap, hash router, lazy screen loader & delegated events. */

import { api, TIMEOUTS } from './api.js';
import { state, invalidate } from './state.js';
import { scopedAlerts } from './logic.js';
import { esc, initModals, withBusy, toast, setErrorBanner } from './ui.js';
import { updateRunningJobs, syncJobPoller } from './jobs-poller.js';
import { openClusterDetailDrawer, closeClusterDetailDrawer } from './detail-drawer.js';
import {
  initModalBindings,
  openWatchModal,
  submitWatchForm,
  openDeepDiveModal,
  toggleDeepDiveRaw,
  copyDeepDiveMarkdown,
  openExperimentModal,
  submitExperimentForm,
  openPostmortemModal,
  submitPostmortemForm,
  openManualFinopsModal,
  submitManualFinopsForm,
} from './modals.js';
import {
  loadScoutScreen,
  loadScoutJobs,
  renderScoutScreen,
  setScoutSubtab,
  runScoutAction,
  toggleWatchActiveAction,
} from './screens/scout.js';
import {
  loadOpportunitiesScreen,
  renderOpportunitiesScreen,
  renderOpportunityList,
  renderKPIs,
  resetOpportunityFilters,
  submitReviewAction,
} from './screens/opportunities.js';
import {
  loadReportScreen,
  downloadReportMarkdown,
} from './screens/report.js';
import {
  loadPortfolioScreen,
  evaluateExperimentAction,
  triggerFinopsEvaluateAction,
} from './screens/portfolio.js';
import {
  loadAlertsScreen,
  renderAlertsScreen,
  ackAlertAction,
} from './screens/alerts.js';
import {
  renderWeightsScreen,
  runCalibrateAction,
  triggerCleanupAction,
} from './screens/weights.js';

const SCREENS = ['scout', 'opportunities', 'report', 'portfolio', 'alerts', 'weights'];

function syncSelectedOpportunities() {
  state.opportunities = state.selectedSlug
    ? state.opportunitiesByWatch[state.selectedSlug] || []
    : [];
}

function renderWatchSelect() {
  const select = document.getElementById('watch-select');
  if (!select) return;
  if (!state.watches.length) {
    select.innerHTML = '<option value="" disabled selected>Chưa có watch — bấm + Watch</option>';
    return;
  }
  select.innerHTML = state.watches
    .map((w) => {
      const markets = (w.markets || []).map((m) => String(m).toUpperCase()).join('/');
      const suffix = w.active ? `${Number(w.opportunity_count || 0)} cụm` : 'tạm dừng';
      const label = `${w.slug} · ${markets} · ${suffix}`;
      return `<option value="${esc(w.slug)}" ${w.slug === state.selectedSlug ? 'selected' : ''}>${esc(label)}</option>`;
    })
    .join('');
}

function renderNavBadges() {
  const oppBadge = document.getElementById('nav-badge-opportunities');
  if (oppBadge) {
    const watch = (state.watches || []).find((w) => w.slug === state.selectedSlug);
    const opps = state.selectedSlug ? state.opportunitiesByWatch[state.selectedSlug] : null;
    const builds = Array.isArray(opps)
      ? opps.filter((o) => o && o.latest_verdict === 'BUILD').length
      : Number(watch?.build_count || 0);
    if (builds > 0) {
      oppBadge.textContent = String(builds);
      oppBadge.className = 'nav-badge is-ok';
      oppBadge.hidden = false;
    } else {
      oppBadge.textContent = '';
      oppBadge.hidden = true;
    }
  }

  const alertBadge = document.getElementById('nav-badge-alerts');
  if (alertBadge) {
    let unread = 0;
    if (state.alertsSummary && typeof state.alertsSummary === 'object') {
      unread = Number(state.alertsSummary.unacknowledged_total || 0);
    } else if (Array.isArray(state.alerts)) {
      unread = scopedAlerts(state.alerts, 'all', null).filter((a) => !a.acknowledged).length;
    }
    if (unread > 0) {
      alertBadge.textContent = String(unread);
      alertBadge.className = 'nav-badge is-alert';
      alertBadge.hidden = false;
    } else {
      alertBadge.textContent = '';
      alertBadge.hidden = true;
    }
  }
}

function applyBootstrap(data) {
  if (!data || typeof data !== 'object') return;
  state.watches = Array.isArray(data.watches) ? data.watches : [];
  state.availableSources = Array.isArray(data.available_sources) ? data.available_sources : [];
  state.calibration = data.calibration || null;
  state.calibrationReadiness = data.calibration_readiness || null;
  state.alertsSummary = data.alerts_summary || {
    unacknowledged_total: 0,
    unacknowledged_by_watch: {},
    unacknowledged_global: 0,
  };
  if (data.finops_status) {
    state.finops = {
      ...state.finops,
      configured: Boolean(data.finops_status.configured),
      posthog_configured: Boolean(data.finops_status.posthog_configured),
      supabase_configured: Boolean(data.finops_status.supabase_configured),
    };
  }
  if (data.retention_days !== undefined && data.retention_days !== null) {
    state.retentionDays = Number(data.retention_days) || 180;
  }

  if (state.selectedSlug && !state.watches.some((w) => w.slug === state.selectedSlug)) {
    state.selectedSlug = null;
  }
  if (!state.selectedSlug && state.watches.length > 0) {
    state.selectedSlug = state.watches[0].slug;
  }
  syncSelectedOpportunities();

  updateRunningJobs(data.running_jobs || []);
  syncJobPoller({ onJobFinished: handleJobsFinished });

  renderWatchSelect();
  renderNavBadges();
  renderKPIs();
  renderWeightsScreen();
}

async function loadBootstrap() {
  try {
    const data = await api('/api/dashboard/bootstrap', {
      timeoutMs: TIMEOUTS.READ,
      abortKey: 'bootstrap',
    });
    setErrorBanner('');
    applyBootstrap(data);
    return true;
  } catch (err) {
    if (err && err.isAborted) return false;
    setErrorBanner(
      `Không tải được trạng thái hệ thống (/api/dashboard/bootstrap): ${
        err && err.message ? err.message : String(err)
      }`
    );
    return false;
  }
}

async function loadGuideSummaries() {
  try {
    const guides = await api('/api/guides', { timeoutMs: TIMEOUTS.READ });
    for (const g of Array.isArray(guides) ? guides : []) {
      const el = document.querySelector(`[data-guide-summary="${CSS.escape(g.id)}"]`);
      if (el) el.textContent = g.summary;
    }
  } catch {
    /* Guide summaries are progressive enhancement; screens still render without them */
  }
}

async function loadActiveScreen({ force = false } = {}) {
  const id = state.activeTab;
  if (id === 'opportunities') {
    await loadOpportunitiesScreen({ force });
    renderNavBadges();
  } else if (id === 'report') {
    await loadReportScreen({ force });
  } else if (id === 'alerts') {
    await loadAlertsScreen({ force });
    renderNavBadges();
    renderKPIs();
  } else if (id === 'scout') {
    await loadScoutScreen({ force });
  } else if (id === 'portfolio') {
    await loadPortfolioScreen({ force });
  } else if (id === 'weights') {
    renderWeightsScreen();
  }
}

async function showScreen(rawId, { force = false } = {}) {
  const id = SCREENS.includes(rawId) ? rawId : 'opportunities';
  state.activeTab = id;
  for (const s of SCREENS) {
    const sec = document.getElementById(`screen-${s}`);
    if (sec) sec.hidden = s !== id;
  }
  document.querySelectorAll('.nav-item[data-screen]').forEach((btn) => {
    if (btn.dataset.screen === id) btn.setAttribute('aria-current', 'page');
    else btn.removeAttribute('aria-current');
  });
  if (location.hash.slice(1) !== id) {
    history.replaceState(null, '', `#${id}`);
  }
  await loadActiveScreen({ force });
}

async function selectWatch(slug) {
  if (!slug) return;
  state.selectedSlug = slug;
  syncSelectedOpportunities();
  closeClusterDetailDrawer();
  renderWatchSelect();
  renderNavBadges();
  renderKPIs();

  if (state.activeTab === 'opportunities') {
    await loadOpportunitiesScreen();
    renderNavBadges();
  } else if (state.activeTab === 'report') {
    await loadReportScreen();
  } else if (state.activeTab === 'alerts') {
    renderAlertsScreen();
    renderKPIs();
  } else if (state.activeTab === 'scout') {
    renderScoutScreen();
  }
}

async function handleJobsFinished() {
  invalidate('all');
  state.opportunitiesByWatch = {};
  state.clusterDetailsByKey = {};
  syncSelectedOpportunities();
  await loadBootstrap();
  await loadActiveScreen({ force: true });
}

async function refreshActive(btn) {
  return withBusy('refresh', btn, async () => {
    invalidate('all');
    state.opportunitiesByWatch = {};
    state.clusterDetailsByKey = {};
    syncSelectedOpportunities();
    await loadBootstrap();
    await loadActiveScreen({ force: true });
    toast('Đã làm mới dữ liệu');
  });
}

async function triggerJob(kind, btn) {
  if (!kind) return;
  const watch = state.selectedSlug;
  const qs = watch ? `?watch=${encodeURIComponent(watch)}` : '';
  return withBusy(`job:${kind}`, btn, async () => {
    try {
      await api(`/api/jobs/${encodeURIComponent(kind)}${qs}`, {
        method: 'POST',
        timeoutMs: TIMEOUTS.WRITE,
      });
      const optimistic = {
        job: kind,
        watch_slug: watch || null,
        status: 'running',
        started_at: new Date().toISOString(),
      };
      updateRunningJobs([optimistic, ...(state.runningJobs || [])]);
      syncJobPoller({ onJobFinished: handleJobsFinished });
      if (state.activeTab === 'opportunities') renderOpportunitiesScreen();
      if (state.activeTab === 'scout') renderScoutScreen();
      toast(`Đã lên lịch ${kind === 'collect' ? 'Thu thập' : kind === 'analyze' ? 'Phân tích' : kind} (${watch || 'tất cả watch'})`);
    } catch (err) {
      if (err && err.status === 409) {
        toast('Tác vụ này đang chạy, vui lòng đợi hoàn tất');
        await loadBootstrap();
      } else {
        toast(`Lỗi kích hoạt ${kind}: ${err && err.message ? err.message : String(err)}`);
      }
    }
  });
}

async function handleDelegatedClick(event) {
  const nav = event.target.closest('.nav-item[data-screen]');
  if (nav) {
    await showScreen(nav.dataset.screen);
    return;
  }

  const btn = event.target.closest('[data-action]');
  if (!btn) return;

  const menu = btn.closest('details.topbar-more');
  if (menu) menu.open = false;

  const d = btn.dataset;
  switch (d.action) {
    case 'new-watch':
      openWatchModal(null, btn);
      break;

    case 'edit-watch': {
      const watch = (state.watches || []).find((w) => w.slug === d.slug);
      if (watch) openWatchModal({ ...watch, _mode: 'edit' }, btn);
      break;
    }

    case 'toggle-watch-active':
      await toggleWatchActiveAction(d.slug || '', d.active === 'true', btn, {
        onChanged: async () => {
          invalidate('all');
          state.opportunitiesByWatch = {};
          syncSelectedOpportunities();
          await loadBootstrap();
          renderScoutScreen();
        },
      });
      break;

    case 'select-watch-and-open':
      if (d.slug) {
        state.selectedSlug = d.slug;
        syncSelectedOpportunities();
        closeClusterDetailDrawer();
        renderWatchSelect();
        renderNavBadges();
        renderKPIs();
        await showScreen('opportunities');
      }
      break;

    case 'watch-from-scout': {
      const idx = Number.parseInt(d.scoutIdx || '-1', 10);
      const niche = state.scoutResults?.niches?.[idx];
      if (niche) {
        openWatchModal(
          {
            slug: niche.slug || '',
            name: niche.name || '',
            description: niche.description || '',
            keywords: niche.keywords || { vi: [], en: [], zh: [] },
          },
          btn
        );
      }
      break;
    }

    case 'submit-watch':
      await submitWatchForm(btn, {
        onSaved: async (slug, mode) => {
          invalidate('all');
          state.opportunitiesByWatch = {};
          if (mode === 'create') state.selectedSlug = slug;
          syncSelectedOpportunities();
          await loadBootstrap();
          await loadActiveScreen({ force: true });
        },
      });
      break;

    case 'scout-subtab':
      await setScoutSubtab(d.subtab || 'watches');
      break;

    case 'scout':
      await runScoutAction(d.mode || 'blue-ocean', d.refresh === 'true', btn);
      break;

    case 'job-filter':
      state.jobKindFilter = d.jobKind || 'all';
      renderScoutScreen();
      break;

    case 'reload-jobs':
      await loadScoutJobs({ force: true });
      break;

    case 'open-jobs':
      state.scoutSubtab = 'jobs';
      await showScreen('scout', { force: true });
      break;

    case 'job':
      await triggerJob(d.kind || '', btn);
      break;

    case 'refresh':
      await refreshActive(btn);
      break;

    case 'goto-screen':
      await showScreen(d.screen || 'opportunities');
      break;

    case 'review':
      await submitReviewAction(d.cluster || '', d.label || '', btn, {
        onReviewSaved: async () => {
          await loadBootstrap();
          renderOpportunitiesScreen();
        },
      });
      break;

    case 'open-cluster-detail':
      await openClusterDetailDrawer(state.selectedSlug, d.cluster || '', btn);
      break;

    case 'deep-dive':
      await openDeepDiveModal(d.cluster || '', btn);
      break;

    case 'drawer-deep-dive':
      await openDeepDiveModal(d.cluster || '', btn, {
        onBeforeOpen: closeClusterDetailDrawer,
        focusTrigger: null,
      });
      break;

    case 'drawer-new-experiment':
      closeClusterDetailDrawer();
      await openExperimentModal(
        {
          watch_slug: d.watch || state.selectedSlug || '',
          cluster_slug: d.cluster || '',
        },
        null
      );
      break;

    case 'dd-toggle-raw':
      toggleDeepDiveRaw();
      break;

    case 'dd-copy-md':
      await copyDeepDiveMarkdown();
      break;

    case 'reset-opp-filters':
      resetOpportunityFilters();
      break;

    case 'retry-report':
      await loadReportScreen({ force: true });
      break;

    case 'download-report':
      downloadReportMarkdown();
      break;

    case 'scroll-to-heading': {
      const target = d.target ? document.getElementById(d.target) : null;
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      break;
    }

    case 'open-experiment':
      await openExperimentModal(null, btn);
      break;

    case 'edit-experiment': {
      const exp = (state.experiments || []).find((e) => e.experiment_id === d.experimentId);
      if (exp) await openExperimentModal({ ...exp, _mode: 'edit' }, btn);
      break;
    }

    case 'submit-experiment':
      await submitExperimentForm(btn, {
        onSaved: async () => {
          invalidate('portfolio');
          await loadPortfolioScreen({ force: true });
        },
      });
      break;

    case 'evaluate-experiment':
      await evaluateExperimentAction(d.experimentId || '', btn, {
        onEvaluated: async () => {
          invalidate(['portfolio', 'alerts']);
          await loadBootstrap();
          await loadPortfolioScreen({ force: true });
        },
      });
      break;

    case 'open-postmortem':
      await openPostmortemModal(
        {
          app_id: d.appId || '',
          experiment_id: d.experimentId || '',
          watch_slug: d.watchSlug || state.selectedSlug || '',
          cluster_slug: d.clusterSlug || '',
        },
        btn
      );
      break;

    case 'submit-postmortem':
      await submitPostmortemForm(btn, {
        onSaved: async () => {
          invalidate('portfolio');
          await loadBootstrap();
          if (state.activeTab === 'portfolio') {
            await loadPortfolioScreen({ force: true });
          }
        },
      });
      break;

    case 'open-finops-manual':
      openManualFinopsModal(null, btn);
      break;

    case 'submit-manual-finops':
      await submitManualFinopsForm(btn, {
        onSaved: async () => {
          invalidate(['portfolio', 'alerts']);
          await loadBootstrap();
          await loadPortfolioScreen({ force: true });
        },
      });
      break;

    case 'evaluate-finops':
      await triggerFinopsEvaluateAction(btn, {
        onEvaluated: async () => {
          invalidate(['portfolio', 'alerts']);
          await loadBootstrap();
          await loadPortfolioScreen({ force: true });
        },
      });
      break;

    case 'alert-scope':
      state.alertScope = d.scope === 'all' ? 'all' : 'watch';
      state.alertLimit = 20;
      renderAlertsScreen();
      renderKPIs();
      break;

    case 'alert-unacked':
      state.alertOnlyUnacked = d.only === 'true';
      state.alertLimit = 20;
      renderAlertsScreen();
      break;

    case 'alert-more':
      state.alertLimit = (state.alertLimit || 20) + 20;
      renderAlertsScreen();
      break;

    case 'ack-alert':
      await ackAlertAction(d.alertId || '', btn, {
        onAcknowledged: async () => {
          renderNavBadges();
          renderKPIs();
          await loadBootstrap();
          renderAlertsScreen();
        },
      });
      break;

    case 'calibrate':
      await runCalibrateAction(btn, {
        onCalibrated: async () => {
          await loadBootstrap();
          renderWeightsScreen();
        },
      });
      break;

    case 'cleanup':
      await triggerCleanupAction(btn, {
        onScheduled: async () => {
          const optimistic = {
            job: 'cleanup',
            watch_slug: null,
            status: 'running',
            started_at: new Date().toISOString(),
          };
          updateRunningJobs([optimistic, ...(state.runningJobs || [])]);
          syncJobPoller({ onJobFinished: handleJobsFinished });
        },
      });
      break;
  }
}

function bindGlobalListeners() {
  document.addEventListener('click', (event) => {
    handleDelegatedClick(event);
  });

  const watchSelect = document.getElementById('watch-select');
  if (watchSelect) {
    watchSelect.addEventListener('change', (event) => {
      if (event.target.value) selectWatch(event.target.value);
    });
  }

  document.addEventListener('input', (event) => {
    const target = event.target;
    if (!target || !target.dataset) return;
    if (target.dataset.noteKey) {
      state.noteDrafts[target.dataset.noteKey] = target.value;
      return;
    }
    if (target.dataset.filter === 'query') {
      state.oppFilters.query = target.value;
      renderOpportunityList();
    }
  });

  document.addEventListener('change', (event) => {
    const target = event.target;
    if (!target || !target.dataset || !target.dataset.filter) return;
    const key = target.dataset.filter;
    if (key === 'verdict' || key === 'review' || key === 'sort') {
      state.oppFilters[key] = target.value;
      renderOpportunityList();
    }
  });

  window.addEventListener('hashchange', () => {
    showScreen(location.hash.slice(1));
  });
}

async function boot() {
  initModals();
  initModalBindings();
  bindGlobalListeners();

  if (window.GuideDrawer && typeof window.GuideDrawer.attach === 'function') {
    window.GuideDrawer.attach({ getCurrentScreen: () => state.activeTab });
  }

  const initialScreen = location.hash.slice(1);
  const validInitial = SCREENS.includes(initialScreen) ? initialScreen : 'opportunities';
  state.activeTab = validInitial;
  for (const s of SCREENS) {
    const sec = document.getElementById(`screen-${s}`);
    if (sec) sec.hidden = s !== validInitial;
  }
  document.querySelectorAll('.nav-item[data-screen]').forEach((btn) => {
    if (btn.dataset.screen === validInitial) btn.setAttribute('aria-current', 'page');
    else btn.removeAttribute('aria-current');
  });

  await Promise.all([loadBootstrap(), loadGuideSummaries()]);
  await loadActiveScreen();
}

boot();

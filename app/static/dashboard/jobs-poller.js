/* Live background job poller and topbar #job-status-pill renderer. */

import { api, abortRequest, TIMEOUTS } from './api.js';
import { state } from './state.js';
import { esc, toast } from './ui.js';

const POLL_INTERVAL_MS = 3000;
const STUCK_AFTER_MIN = 120;

const JOB_LABELS = {
  collect: 'Thu thập',
  analyze: 'Phân tích',
  cleanup: 'Dọn dữ liệu',
  scout: 'Tìm ngách',
  deep_dive: 'Deep-Dive',
};

let pollTimer = null;
let pollGeneration = 0;
let activePollGen = -1;
let onFinishedCallback = null;
let visibilityBound = false;

function jobKey(j) {
  return `${j?.job || ''}:${j?.watch_slug || ''}`;
}

function parseStartedMs(iso) {
  if (!iso) return null;
  const raw = String(iso);
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : `${raw}Z`);
  return Number.isNaN(d.getTime()) ? null : d.getTime();
}

function isActiveRunningJob(j) {
  if (!j || j.status !== 'running') return false;
  const startedMs = parseStartedMs(j.started_at);
  if (startedMs === null) return true;
  const ageMin = (Date.now() - startedMs) / 60000;
  return ageMin <= STUCK_AFTER_MIN;
}

function dedupeRunning(jobs) {
  const seen = new Set();
  const out = [];
  for (const j of Array.isArray(jobs) ? jobs : []) {
    if (!isActiveRunningJob(j)) continue;
    const key = jobKey(j);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(j);
  }
  return out;
}

function formatElapsed(iso) {
  const startedMs = parseStartedMs(iso);
  if (startedMs === null) return '';
  const sec = Math.max(0, Math.floor((Date.now() - startedMs) / 1000));
  if (sec < 60) return `${sec}s`;
  const min = Math.floor(sec / 60);
  const rem = sec % 60;
  return rem ? `${min}m${rem}s` : `${min}m`;
}

export function renderJobPill() {
  const pill = document.getElementById('job-status-pill');
  if (!pill) return;
  const active = state.runningJobs || [];
  if (!active.length) {
    pill.hidden = true;
    pill.innerHTML = '';
    return;
  }
  const first = active[0];
  const label = JOB_LABELS[first.job] || first.job || 'Job';
  const target = first.watch_slug || 'tất cả';
  const elapsed = formatElapsed(first.started_at);
  const extra = active.length > 1 ? ` (+${active.length - 1})` : '';
  const text = `${label}: ${target}${elapsed ? ` · ${elapsed}` : ''}${extra}`;
  pill.innerHTML = `<span class="pulse-dot" aria-hidden="true"></span><span>${esc(text)}</span>`;
  pill.hidden = false;
}

export function updateRunningJobs(jobs) {
  pollGeneration += 1;
  activePollGen = -1;
  abortRequest('jobs-poll');
  state.runningJobs = dedupeRunning(jobs);
  renderJobPill();
  if (!state.runningJobs.length) {
    stopJobPoller();
  }
}

export function stopJobPoller() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function pollOnce() {
  const gen = pollGeneration;
  if (activePollGen === gen || document.hidden || !state.runningJobs.length) return;
  activePollGen = gen;
  const prevJobs = state.runningJobs.slice();
  try {
    const freshJobs = await api('/api/jobs?limit=10', {
      timeoutMs: TIMEOUTS.READ,
      abortKey: 'jobs-poll',
    });
    if (gen !== pollGeneration) return;
    if (Array.isArray(freshJobs)) {
      state.jobs = freshJobs;
      const nextRunning = dedupeRunning(freshJobs);
      const nextKeys = new Set(nextRunning.map(jobKey));
      const finished = [];

      for (const prev of prevJobs) {
        const key = jobKey(prev);
        if (nextKeys.has(key)) continue;
        const matched = freshJobs.find(
          (j) => jobKey(j) === key && j.status !== 'running'
        );
        finished.push(matched || { ...prev, status: 'done' });
      }

      state.runningJobs = nextRunning;
      renderJobPill();

      if (!state.runningJobs.length) {
        stopJobPoller();
      }

      if (finished.length) {
        stopJobPoller();
        for (const f of finished) {
          const name = JOB_LABELS[f.job] || f.job || 'Job';
          const target = f.watch_slug ? ` (${f.watch_slug})` : '';
          if (f.status === 'failed') {
            toast(`Job ${name}${target} gặp lỗi${f.error ? `: ${f.error}` : ''}`);
          } else {
            toast(`Hoàn tất ${name}${target}`);
          }
        }
        try {
          if (typeof onFinishedCallback === 'function') {
            await onFinishedCallback(finished);
          }
        } finally {
          if (state.runningJobs.length && !document.hidden) {
            syncJobPoller();
          }
        }
      }
    }
  } catch (err) {
    if (gen !== pollGeneration) return;
    if (!err || !err.isAborted) {
      renderJobPill();
    }
  } finally {
    if (activePollGen === gen) {
      activePollGen = -1;
    }
  }
}

function handleVisibilityChange() {
  if (document.hidden) {
    stopJobPoller();
  } else if (state.runningJobs.length) {
    syncJobPoller({ onJobFinished: onFinishedCallback });
    pollOnce();
  }
}

export function syncJobPoller({ onJobFinished } = {}) {
  if (typeof onJobFinished === 'function') {
    onFinishedCallback = onJobFinished;
  }
  if (!visibilityBound && typeof document !== 'undefined') {
    visibilityBound = true;
    document.addEventListener('visibilitychange', handleVisibilityChange);
  }
  renderJobPill();
  if (!state.runningJobs.length || (typeof document !== 'undefined' && document.hidden)) {
    stopJobPoller();
    return;
  }
  if (!pollTimer) {
    pollTimer = setInterval(() => {
      if (document.hidden || !state.runningJobs.length) {
        stopJobPoller();
        return;
      }
      renderJobPill();
      pollOnce();
    }, POLL_INTERVAL_MS);
  }
}

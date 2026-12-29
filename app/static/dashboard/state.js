/* Centralized dashboard state store, TTL cache helpers & async sequence guards. */

export const DEFAULT_TTL_MS = 30000;

export const state = {
  watches: [],
  selectedSlug: null,
  availableSources: [],
  retentionDays: 180,
  activeTab: 'opportunities',
  scoutSubtab: 'watches',

  opportunities: [],
  opportunitiesByWatch: {},
  reportByWatch: {},
  clusterDetailsByKey: {},
  reviewsByKey: {},
  noteDrafts: {},

  oppFilters: {
    verdict: 'all',
    review: 'all',
    query: '',
    sort: 'score',
  },

  alerts: [],
  alertsSummary: {
    unacknowledged_total: 0,
    unacknowledged_by_watch: {},
    unacknowledged_global: 0,
  },
  quotas: [],
  alertScope: 'watch',
  alertOnlyUnacked: false,
  alertLimit: 20,

  scoutResults: null,
  jobs: [],
  runningJobs: [],
  jobKindFilter: 'all',

  experiments: [],
  postmortems: [],
  finops: {
    configured: false,
    posthog_configured: false,
    supabase_configured: false,
    snapshots: [],
  },

  calibration: null,
  calibrationReadiness: null,

  loadedAt: {},
  seq: {},
};

export function isFresh(key, ttlMs = DEFAULT_TTL_MS) {
  const ts = state.loadedAt[key];
  if (!ts) return false;
  return Date.now() - ts < ttlMs;
}

export function markLoaded(key) {
  const now = Date.now();
  state.loadedAt[key] = now;
  return now;
}

export function invalidate(keys) {
  if (!keys || keys === 'all') {
    state.loadedAt = {};
    return;
  }
  const list = Array.isArray(keys) ? keys : [keys];
  for (const rawKey of list) {
    if (!rawKey) continue;
    const key = String(rawKey);
    if (key.endsWith('*')) {
      const prefix = key.slice(0, -1);
      for (const existing of Object.keys(state.loadedAt)) {
        if (existing.startsWith(prefix)) delete state.loadedAt[existing];
      }
    } else {
      delete state.loadedAt[key];
    }
  }
}

export function nextSeq(key) {
  const next = (state.seq[key] || 0) + 1;
  state.seq[key] = next;
  return next;
}

export function isCurrentSeq(key, seq) {
  return state.seq[key] === seq;
}

/* Pure, zero-DOM dashboard logic (directly testable under Node ESM). */

export const MIN_DECISIVE_SAMPLES = 6;

const ESC_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ESC_MAP[c]);
}

export function codeSpans(text) {
  return esc(text).replace(/`([^`]+)`/g, '<code>$1</code>');
}

export const ALERT_META = Object.freeze({
  opportunity_build: Object.freeze({ tone: 'ok', label: 'Cơ hội BUILD' }),
  cluster_rising: Object.freeze({ tone: 'warn', label: 'Cụm đang tăng' }),
  connector_paused: Object.freeze({ tone: 'warn', label: 'Connector tạm dừng' }),
  quota_warning: Object.freeze({ tone: 'warn', label: 'Sắp hết quota' }),
  quota_exhausted: Object.freeze({ tone: 'danger', label: 'Hết quota' }),
  finops_anomaly: Object.freeze({ tone: 'danger', label: 'Bất thường chi phí AI' }),
  finops_margin_breach: Object.freeze({ tone: 'danger', label: 'Vi phạm biên lãi' }),
  finops_override_breach: Object.freeze({ tone: 'danger', label: 'Tỷ lệ sửa AI cao' }),
  validation_decision: Object.freeze({ tone: 'info', label: 'Quyết định kiểm chứng' }),
  studio_weekly_digest: Object.freeze({ tone: 'info', label: 'Tổng hợp tuần Studio' }),
});

function severityToTone(severity) {
  const s = String(severity || '').toLowerCase();
  if (s === 'high' || s === 'critical' || s === 'danger') return 'danger';
  if (s === 'warning' || s === 'warn') return 'warn';
  return 'info';
}

export function alertMeta(kind, severity) {
  const key = String(kind || '');
  if (Object.prototype.hasOwnProperty.call(ALERT_META, key)) {
    return { ...ALERT_META[key] };
  }
  return {
    tone: severityToTone(severity),
    label: key || 'Cảnh báo',
  };
}

export function scopedAlerts(alerts, scope, selectedSlug) {
  if (!Array.isArray(alerts)) return [];
  if (scope === 'all' || !selectedSlug) return alerts.filter(Boolean);
  return alerts.filter((a) => a && (!a.watch_slug || a.watch_slug === selectedSlug));
}

export function computeCalibrateReadiness(bootstrapReadiness, reviewsByKey, postmortems) {
  if (bootstrapReadiness && typeof bootstrapReadiness === 'object') {
    const minRequired = Number(bootstrapReadiness.min_required ?? MIN_DECISIVE_SAMPLES);
    const reviewApprove = Number(bootstrapReadiness.review_approve ?? 0);
    const reviewReject = Number(bootstrapReadiness.review_reject ?? 0);
    const postmortemScale = Number(bootstrapReadiness.postmortem_scale ?? 0);
    const postmortemKill = Number(bootstrapReadiness.postmortem_kill ?? 0);
    const positiveCount = Number(
      bootstrapReadiness.positive_count ?? reviewApprove + postmortemScale
    );
    const negativeCount = Number(
      bootstrapReadiness.negative_count ?? reviewReject + postmortemKill
    );
    const totalDecisive = Number(
      bootstrapReadiness.total_decisive ?? positiveCount + negativeCount
    );
    const ready =
      typeof bootstrapReadiness.ready === 'boolean'
        ? bootstrapReadiness.ready
        : totalDecisive >= minRequired && positiveCount > 0 && negativeCount > 0;
    return {
      ready,
      positiveCount,
      negativeCount,
      totalDecisive,
      minRequired,
      reviewApprove,
      reviewReject,
      postmortemScale,
      postmortemKill,
    };
  }

  const reviewValues = Array.isArray(reviewsByKey)
    ? reviewsByKey
    : reviewsByKey && typeof reviewsByKey === 'object'
      ? Object.values(reviewsByKey)
      : [];

  let reviewApprove = 0;
  let reviewReject = 0;
  for (const r of reviewValues) {
    if (!r) continue;
    if (r.label === 'approve') reviewApprove += 1;
    else if (r.label === 'reject') reviewReject += 1;
  }

  let postmortemScale = 0;
  let postmortemKill = 0;
  if (Array.isArray(postmortems)) {
    for (const p of postmortems) {
      if (!p) continue;
      if (p.outcome === 'scale') postmortemScale += 1;
      else if (p.outcome === 'kill') postmortemKill += 1;
    }
  }

  const positiveCount = reviewApprove + postmortemScale;
  const negativeCount = reviewReject + postmortemKill;
  const totalDecisive = positiveCount + negativeCount;
  const minRequired = MIN_DECISIVE_SAMPLES;
  const ready =
    totalDecisive >= minRequired && positiveCount > 0 && negativeCount > 0;

  return {
    ready,
    positiveCount,
    negativeCount,
    totalDecisive,
    minRequired,
    reviewApprove,
    reviewReject,
    postmortemScale,
    postmortemKill,
  };
}

function findReviewForCluster(opp, reviewsByKey, watchSlug) {
  if (!reviewsByKey || !opp || !opp.cluster_slug) return null;
  const slug = opp.cluster_slug;
  const ws = watchSlug || opp.watch_slug || '';
  if (ws) {
    return reviewsByKey[`${ws}:${slug}`] || null;
  }
  if (Object.prototype.hasOwnProperty.call(reviewsByKey, slug)) {
    return reviewsByKey[slug] || null;
  }
  const suffix = `:${slug}`;
  for (const [k, v] of Object.entries(reviewsByKey)) {
    if (k.endsWith(suffix)) return v;
  }
  return null;
}

export function computeWatchStage(watch, opportunities, reviewsByKey, runningJobs) {
  const opps = Array.isArray(opportunities) ? opportunities : [];
  const jobs = Array.isArray(runningJobs) ? runningJobs : [];
  const slug = watch && watch.slug ? watch.slug : '';

  const runningForWatch = jobs.filter(
    (j) => j && j.status === 'running' && (!j.watch_slug || j.watch_slug === slug)
  );
  const isCollecting = runningForWatch.some((j) => j.job === 'collect');
  const isAnalyzing = runningForWatch.some((j) => j.job === 'analyze');

  const oppCount = Math.max(opps.length, Number(watch?.opportunity_count || 0));
  const hasReport = Boolean(watch?.has_report);
  const hasAnalyzed = oppCount > 0 || hasReport;
  const hasCollected =
    hasAnalyzed || Boolean(watch?.has_collected) || Boolean(watch?.last_collected_at);

  const buildCount =
    opps.length > 0
      ? opps.filter((o) => o && o.latest_verdict === 'BUILD').length
      : Number(watch?.build_count || 0);

  let reviewedCount = 0;
  if (slug && reviewsByKey && typeof reviewsByKey === 'object') {
    const prefix = `${slug}:`;
    for (const [k, v] of Object.entries(reviewsByKey)) {
      if (k.startsWith(prefix) && v && v.label) reviewedCount += 1;
    }
  }

  let currentStep = 1;
  if (!slug) {
    currentStep = 1;
  } else if (hasAnalyzed) {
    currentStep = 4;
  } else if (hasCollected || isAnalyzing) {
    currentStep = 3;
  } else {
    currentStep = 2;
  }

  const stepStatus = (num) => {
    if (num < currentStep) return 'done';
    if (num === currentStep) return 'current';
    return 'pending';
  };

  const steps = [
    {
      num: 1,
      key: 'watch',
      title: 'Tạo Watch',
      status: stepStatus(1),
      desc: slug ? `Đang theo dõi ${slug}` : 'Chưa có Watch nào được chọn.',
      action: slug ? null : { action: 'new-watch', label: '+ Tạo Watch' },
    },
    {
      num: 2,
      key: 'collect',
      title: 'Thu thập dữ liệu',
      status: stepStatus(2),
      desc: isCollecting
        ? 'Đang thu thập dữ liệu từ các nguồn...'
        : hasCollected
          ? 'Đã có dữ liệu thô để phân tích.'
          : 'Chạy Thu thập để gom đánh giá và phản hồi người dùng.',
      action:
        slug && currentStep === 2 && !isCollecting
          ? { action: 'job', kind: 'collect', label: 'Bắt đầu Thu thập' }
          : null,
    },
    {
      num: 3,
      key: 'analyze',
      title: 'Phân tích & Chấm điểm',
      status: stepStatus(3),
      desc: isAnalyzing
        ? 'Đang gom cụm và chấm điểm cơ hội...'
        : hasAnalyzed
          ? `${oppCount} cụm cơ hội (${buildCount} BUILD).`
          : 'Chạy Phân tích để trích xuất nỗi đau và chấm điểm.',
      action:
        slug && currentStep === 3 && !isAnalyzing
          ? { action: 'job', kind: 'analyze', label: 'Chạy Phân tích' }
          : null,
    },
    {
      num: 4,
      key: 'review',
      title: 'Duyệt nhãn & Kiểm chứng',
      status: stepStatus(4),
      desc: hasAnalyzed
        ? `Đã gắn nhãn ${reviewedCount} cụm · ${buildCount} cụm BUILD sẵn sàng kiểm chứng.`
        : 'Gắn nhãn Approve / Watch / Reject rồi chạy Deep-Dive hoặc Thí nghiệm 14 ngày.',
      action: null,
    },
  ];

  return {
    currentStep,
    isCollecting,
    isAnalyzing,
    hasRunningJob: isCollecting || isAnalyzing,
    reviewedCount,
    buildCount,
    steps,
  };
}

export function filterOpportunities(opportunities, reviewsByKey, filters = {}) {
  if (!Array.isArray(opportunities)) return [];
  const {
    verdict = 'all',
    review = 'all',
    query = '',
    sort = 'score',
    watchSlug = '',
  } = filters || {};

  const verdictNorm = String(verdict || 'all').toUpperCase();
  const reviewNorm = String(review || 'all').toLowerCase();
  const q = String(query || '').trim().toLowerCase();

  const filtered = opportunities.filter((opp) => {
    if (!opp) return false;
    if (verdictNorm && verdictNorm !== 'ALL') {
      if (String(opp.latest_verdict || '').toUpperCase() !== verdictNorm) {
        return false;
      }
    }
    if (reviewNorm && reviewNorm !== 'all') {
      const rev = findReviewForCluster(opp, reviewsByKey, watchSlug);
      const label = rev && rev.label ? String(rev.label).toLowerCase() : '';
      if (reviewNorm === 'unreviewed') {
        if (label) return false;
      } else if (label !== reviewNorm) {
        return false;
      }
    }
    if (q) {
      const terms = Array.isArray(opp.top_terms) ? opp.top_terms.join(' ') : '';
      const quotes = Array.isArray(opp.evidence_quotes)
        ? opp.evidence_quotes.map((e) => (e && e.quote ? e.quote : '')).join(' ')
        : '';
      const haystack = `${opp.title || ''} ${opp.cluster_slug || ''} ${opp.description || ''} ${terms} ${quotes}`.toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });

  const numOrNegInf = (v) => {
    if (v === null || v === undefined || v === '') return -Infinity;
    const n = Number(v);
    return Number.isFinite(n) ? n : -Infinity;
  };

  filtered.sort((a, b) => {
    if (sort === 'growth') {
      const aVal = numOrNegInf(a.growth_pct);
      const bVal = numOrNegInf(b.growth_pct);
      if (aVal !== bVal) return bVal - aVal;
    } else if (sort === 'authors') {
      const diff = Number(b.unique_authors || 0) - Number(a.unique_authors || 0);
      if (diff !== 0) return diff;
    } else if (sort === 'mentions') {
      const diff = Number(b.total_mentions || 0) - Number(a.total_mentions || 0);
      if (diff !== 0) return diff;
    }
    const aScore = numOrNegInf(a.latest_score);
    const bScore = numOrNegInf(b.latest_score);
    return aScore === bScore ? 0 : bScore - aScore;
  });

  return filtered;
}

export function buildSparklineData(weeklyMetrics, width = 420, height = 76) {
  const list = Array.isArray(weeklyMetrics) ? weeklyMetrics.filter(Boolean) : [];
  if (!list.length) {
    return { path: '', areaPath: '', points: [], min: 0, max: 0, width, height };
  }

  const padX = 8;
  const padY = 8;
  const values = list.map((m) => {
    const n = Number(m.mentions ?? 0);
    return Number.isFinite(n) ? n : 0;
  });
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min;
  const innerW = Math.max(1, width - padX * 2);
  const innerH = Math.max(1, height - padY * 2);
  const round1 = (n) => Math.round(n * 10) / 10;

  const points = list.map((m, i) => {
    const v = values[i];
    const x =
      list.length === 1 ? round1(width / 2) : round1(padX + (i / (list.length - 1)) * innerW);
    const y =
      range === 0 ? round1(height / 2) : round1(height - padY - ((v - min) / range) * innerH);
    return {
      x,
      y,
      week: String(m.week || ''),
      mentions: v,
      score: m.score ?? null,
      unique_authors: m.unique_authors ?? null,
    };
  });

  let path;
  let areaPath;
  const baseY = round1(height - padY);
  if (points.length === 1) {
    const p = points[0];
    path = `M${padX} ${p.y} L${round1(width - padX)} ${p.y}`;
    areaPath = `${path} L${round1(width - padX)} ${baseY} L${padX} ${baseY} Z`;
  } else {
    path = 'M' + points.map((p) => `${p.x} ${p.y}`).join(' L');
    const first = points[0];
    const last = points[points.length - 1];
    areaPath = `${path} L${last.x} ${baseY} L${first.x} ${baseY} Z`;
  }

  return { path, areaPath, points, min, max, width, height };
}

export function slugify(text) {
  return String(text ?? '')
    .replace(/[đĐ]/g, 'd')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .replace(/-{2,}/g, '-');
}

/* Fetch client with tiered timeouts, abort-by-key registry, and clean Vietnamese errors. */

export const TIMEOUTS = Object.freeze({
  READ: 15000,
  WRITE: 30000,
  FINOPS: 60000,
  SCOUT: 120000,
  DEEP_DIVE: 180000,
});

const abortControllers = new Map();

export class ApiError extends Error {
  constructor(message, { status = 0, path = '', detail = '', isTimeout = false, isAborted = false } = {}) {
    super(message);
    this.name = isAborted ? 'AbortError' : 'ApiError';
    this.status = status;
    this.path = path;
    this.detail = detail;
    this.isTimeout = isTimeout;
    this.isAborted = isAborted;
  }
}

export function abortRequest(abortKey) {
  if (!abortKey) return;
  const prev = abortControllers.get(abortKey);
  if (prev) {
    prev.abort('superseded');
    abortControllers.delete(abortKey);
  }
}

function extractDetail(rawText) {
  const txt = String(rawText || '').trim();
  if (!txt) return '';
  try {
    const parsed = JSON.parse(txt);
    if (typeof parsed === 'string') return parsed;
    if (parsed && typeof parsed.detail === 'string') return parsed.detail;
    if (parsed && Array.isArray(parsed.detail)) {
      return parsed.detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
    }
    if (parsed && typeof parsed.message === 'string') return parsed.message;
  } catch {
    /* keep raw text */
  }
  return txt.length > 240 ? `${txt.slice(0, 240)}…` : txt;
}

function formatHttpError(status, detail) {
  const suffix = detail ? `: ${detail}` : '';
  if (status === 403) return `Không có quyền thực hiện thao tác này (403)${suffix}`;
  if (status === 404) return `Không tìm thấy dữ liệu (404)${suffix}`;
  if (status === 409) return `Xung đột trạng thái — tác vụ hoặc dữ liệu đã tồn tại (409)${suffix}`;
  if (status >= 500) return `Lỗi máy chủ (${status})${suffix}`;
  return `Lỗi ${status}${suffix}`;
}

export async function api(path, opts = {}) {
  const {
    method = 'GET',
    body,
    timeoutMs,
    abortKey,
    headers = {},
    signal: externalSignal,
    ...fetchOpts
  } = opts;

  const upperMethod = String(method || 'GET').toUpperCase();
  const effectiveTimeout =
    timeoutMs ?? (upperMethod === 'GET' ? TIMEOUTS.READ : TIMEOUTS.WRITE);

  if (abortKey) abortRequest(abortKey);

  const ctrl = new AbortController();
  if (abortKey) abortControllers.set(abortKey, ctrl);

  const onExternalAbort = () => ctrl.abort(externalSignal?.reason || 'aborted');
  if (externalSignal) {
    if (externalSignal.aborted) onExternalAbort();
    else externalSignal.addEventListener('abort', onExternalAbort, { once: true });
  }

  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    ctrl.abort('timeout');
  }, effectiveTimeout);

  let serializedBody = body;
  const reqHeaders = { Accept: 'application/json', ...headers };
  if (body !== undefined && body !== null && !(typeof FormData !== 'undefined' && body instanceof FormData)) {
    if (typeof body !== 'string') serializedBody = JSON.stringify(body);
    if (!('Content-Type' in reqHeaders) && !('content-type' in reqHeaders)) {
      reqHeaders['Content-Type'] = 'application/json';
    }
  }

  let res;
  try {
    res = await fetch(path, {
      ...fetchOpts,
      method: upperMethod,
      body: serializedBody,
      headers: reqHeaders,
      signal: ctrl.signal,
    });
  } catch (err) {
    if (timedOut || ctrl.signal.reason === 'timeout') {
      throw new ApiError(
        `Hết thời gian chờ sau ${Math.round(effectiveTimeout / 1000)}s (${path})`,
        { path, isTimeout: true }
      );
    }
    if (ctrl.signal.reason === 'superseded' || (err && err.name === 'AbortError')) {
      throw new ApiError(`Yêu cầu đã bị hủy (${path})`, { path, isAborted: true });
    }
    throw new ApiError(
      `Không thể kết nối máy chủ (${path}): ${err && err.message ? err.message : String(err)}`,
      { path }
    );
  } finally {
    clearTimeout(timer);
    if (externalSignal) externalSignal.removeEventListener('abort', onExternalAbort);
    if (abortKey && abortControllers.get(abortKey) === ctrl) {
      abortControllers.delete(abortKey);
    }
  }

  if (!res.ok) {
    const raw = await res.text().catch(() => '');
    const detail = extractDetail(raw);
    throw new ApiError(formatHttpError(res.status, detail), {
      status: res.status,
      path,
      detail,
    });
  }

  if (res.status === 204) return null;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) return res.json();
  const txt = await res.text();
  return txt ? JSON.parse(txt) : null;
}

"""Read-only PostHog HogQL & LLM Analytics client for Pillar 6 FinOps."""

from __future__ import annotations

import logging
import math
from typing import Any

import httpx

from governance.finops_evaluator import validate_app_id

logger = logging.getLogger(__name__)

DEFAULT_POSTHOG_HOST = "https://app.posthog.com"

_METRICS_COLUMNS = [
    "unique_visitors",
    "tool_starts",
    "tool_completions",
    "tfvc_median_sec",
    "ai_accepted",
    "ai_overridden",
    "share_exports",
    "ai_cost_usd",
    "ai_generations_count",
]


def _safe_int(val: Any) -> int:
    if val is None:
        return 0
    try:
        f = float(val)
        return 0 if math.isnan(f) or math.isinf(f) else int(f)
    except (TypeError, ValueError):
        return 0


def _safe_float(val: Any) -> float:
    if val is None:
        return 0.0
    try:
        f = float(val)
        return 0.0 if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return 0.0


class PostHogFinopsClient:
    """Strictly read-only PostHog HogQL query client.

    Never writes to PostHog and never logs or returns the personal API key.
    """

    def __init__(
        self,
        host: str | None = None,
        project_id: str | None = None,
        api_key: str | None = None,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.host = (host or DEFAULT_POSTHOG_HOST).strip().rstrip("/") or DEFAULT_POSTHOG_HOST
        self.project_id = (project_id or "").strip() or None
        self._api_key = (api_key or "").strip() or None
        self._http_client = http_client
        self._timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.project_id and self._api_key)

    def __repr__(self) -> str:
        return (
            f"PostHogFinopsClient(host={self.host!r}, "
            f"project_id={self.project_id!r}, configured={self.configured})"
        )

    async def _run_hogql(self, hogql: str, *, app_id: str) -> tuple[dict[str, Any] | None, str | None]:
        url = f"{self.host}/api/projects/{self.project_id}/query/"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {"query": {"kind": "HogQLQuery", "query": hogql}}

        try:
            if self._http_client is not None:
                resp = await self._http_client.post(url, headers=headers, json=payload)
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            err_name = type(exc).__name__
            logger.warning("PostHog query failed for app_id=%s (%s)", app_id, err_name)
            return None, f"http_error:{err_name}"

        if resp.status_code >= 400:
            logger.warning(
                "PostHog query returned HTTP %d for app_id=%s", resp.status_code, app_id
            )
            return None, f"http_status:{resp.status_code}"

        try:
            data = resp.json()
        except ValueError:
            logger.warning("PostHog query returned invalid JSON for app_id=%s", app_id)
            return None, "invalid_json"

        if not isinstance(data, dict):
            return None, "unexpected_payload"
        return data, None

    async def fetch_app_metrics(self, app_id: str, window_days: int = 14) -> dict[str, Any]:
        """Aggregate FinOps product & AI metrics for an app over `window_days`."""
        safe_app_id = validate_app_id(app_id)
        if not self.configured:
            return {
                "status": "unconfigured",
                "configured": False,
                "app_id": safe_app_id,
            }

        days = max(1, int(window_days))
        hogql = (
            "SELECT "
            "count(DISTINCT if(event = 'studio_visit', distinct_id, NULL)) AS unique_visitors, "
            "countIf(event = 'tool_started') AS tool_starts, "
            "countIf(event = 'tool_completed') AS tool_completions, "
            "medianIf(toFloat(properties.duration_ms) / 1000.0, event = 'tool_completed') AS tfvc_median_sec, "
            "countIf(event = 'ai_output_accepted') AS ai_accepted, "
            "countIf(event = 'ai_output_overridden') AS ai_overridden, "
            "countIf(event = 'share_card_exported') AS share_exports, "
            "sumIf(toFloat(properties.$ai_total_cost_usd), event = '$ai_generation') AS ai_cost_usd, "
            "countIf(event = '$ai_generation') AS ai_generations_count "
            "FROM events "
            f"WHERE properties.app_id = '{safe_app_id}' "
            f"AND timestamp >= now() - INTERVAL {days} DAY"
        )

        data, err = await self._run_hogql(hogql, app_id=safe_app_id)
        if err is not None or data is None:
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "error": err or "unknown_error",
            }

        columns = data.get("columns") or _METRICS_COLUMNS
        results = data.get("results") or []
        row_values = results[0] if results and isinstance(results[0], (list, tuple)) else []
        mapped = {str(col): row_values[idx] if idx < len(row_values) else None for idx, col in enumerate(columns)}

        return {
            "status": "ok",
            "configured": True,
            "app_id": safe_app_id,
            "window_days": days,
            "unique_visitors": _safe_int(mapped.get("unique_visitors")),
            "tool_starts": _safe_int(mapped.get("tool_starts")),
            "tool_completions": _safe_int(mapped.get("tool_completions")),
            "tfvc_median_sec": round(_safe_float(mapped.get("tfvc_median_sec")), 2),
            "ai_accepted": _safe_int(mapped.get("ai_accepted")),
            "ai_overridden": _safe_int(mapped.get("ai_overridden")),
            "share_exports": _safe_int(mapped.get("share_exports")),
            "ai_cost_usd": round(_safe_float(mapped.get("ai_cost_usd")), 4),
            "ai_generations_count": _safe_int(mapped.get("ai_generations_count")),
        }

    async def fetch_15m_anomalies(
        self,
        app_id: str,
        user_threshold_usd: float = 0.50,
        app_threshold_usd: float = 10.0,
    ) -> dict[str, Any]:
        """Check 15m per-user non-paid AI spend and 1h app total AI spend circuit breakers."""
        safe_app_id = validate_app_id(app_id)
        if not self.configured:
            return {
                "status": "unconfigured",
                "configured": False,
                "app_id": safe_app_id,
                "breached": False,
                "anomalies": [],
            }

        user_hogql = (
            "SELECT "
            "distinct_id, "
            "coalesce(toString(properties.ip_hash), '') AS ip_hash, "
            "sum(toFloat(properties.$ai_total_cost_usd)) AS spend_usd "
            "FROM events "
            f"WHERE properties.app_id = '{safe_app_id}' "
            "AND event = '$ai_generation' "
            "AND coalesce(properties.is_paid, false) = false "
            "AND timestamp >= now() - INTERVAL 15 MINUTE "
            "GROUP BY distinct_id, ip_hash "
            "ORDER BY spend_usd DESC "
            "LIMIT 20"
        )
        app_hogql = (
            "SELECT sum(toFloat(properties.$ai_total_cost_usd)) AS app_hourly_cost_usd "
            "FROM events "
            f"WHERE properties.app_id = '{safe_app_id}' "
            "AND event = '$ai_generation' "
            "AND timestamp >= now() - INTERVAL 1 HOUR"
        )

        user_data, user_err = await self._run_hogql(user_hogql, app_id=safe_app_id)
        if user_err is not None or user_data is None:
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "breached": False,
                "anomalies": [],
                "error": user_err or "unknown_error",
            }

        app_data, app_err = await self._run_hogql(app_hogql, app_id=safe_app_id)
        if app_err is not None or app_data is None:
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "breached": False,
                "anomalies": [],
                "error": app_err or "unknown_error",
            }

        anomalies: list[dict[str, Any]] = []
        for row in user_data.get("results") or []:
            if not isinstance(row, (list, tuple)) or len(row) < 3:
                continue
            distinct_id = str(row[0] or "")
            ip_hash = str(row[1] or "")
            spend_usd = round(_safe_float(row[2]), 4)
            if spend_usd > user_threshold_usd:
                anomalies.append(
                    {
                        "type": "user_15m_spend",
                        "distinct_id": distinct_id,
                        "ip_hash": ip_hash,
                        "spend_usd": spend_usd,
                        "threshold_usd": user_threshold_usd,
                    }
                )

        app_rows = app_data.get("results") or []
        app_hourly_cost_usd = (
            round(_safe_float(app_rows[0][0]), 4)
            if app_rows and isinstance(app_rows[0], (list, tuple)) and len(app_rows[0]) >= 1
            else 0.0
        )
        if app_hourly_cost_usd > app_threshold_usd:
            anomalies.append(
                {
                    "type": "app_1h_spend",
                    "spend_usd": app_hourly_cost_usd,
                    "threshold_usd": app_threshold_usd,
                }
            )

        return {
            "status": "ok",
            "configured": True,
            "app_id": safe_app_id,
            "breached": bool(anomalies),
            "app_hourly_cost_usd": app_hourly_cost_usd,
            "user_threshold_usd": user_threshold_usd,
            "app_threshold_usd": app_threshold_usd,
            "anomalies": anomalies,
        }

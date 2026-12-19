"""Read-only Supabase REST client querying `public.studio_finops_daily`."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from governance.finops_evaluator import estimate_rail_fee_usd, validate_app_id

logger = logging.getLogger(__name__)


class SupabaseFinopsClient:
    """Strictly read-only Supabase REST client for `studio_finops_daily`.

    Never performs write operations and never logs or returns the readonly key.
    """

    def __init__(
        self,
        url: str | None = None,
        readonly_key: str | None = None,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.url = (url or "").strip().rstrip("/") or None
        self._readonly_key = (readonly_key or "").strip() or None
        self._http_client = http_client
        self._timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.url and self._readonly_key)

    def __repr__(self) -> str:
        return f"SupabaseFinopsClient(url={self.url!r}, configured={self.configured})"

    async def fetch_revenue_summary(
        self, app_id: str, window_days: int = 14
    ) -> dict[str, Any]:
        """Read and aggregate daily revenue & rail fees from `studio_finops_daily`."""
        safe_app_id = validate_app_id(app_id)
        if not self.configured:
            return {
                "status": "unconfigured",
                "configured": False,
                "app_id": safe_app_id,
            }

        days = max(1, int(window_days))
        start_day = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
        endpoint = f"{self.url}/rest/v1/studio_finops_daily"
        params = {
            "app_id": f"eq.{safe_app_id}",
            "day": f"gte.{start_day}",
        }
        headers = {
            "apikey": self._readonly_key or "",
            "Authorization": f"Bearer {self._readonly_key or ''}",
            "Accept": "application/json",
        }

        try:
            if self._http_client is not None:
                resp = await self._http_client.get(endpoint, params=params, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.get(endpoint, params=params, headers=headers)
        except httpx.HTTPError as exc:
            err_name = type(exc).__name__
            logger.warning("Supabase FinOps query failed for app_id=%s (%s)", safe_app_id, err_name)
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "error": f"http_error:{err_name}",
            }

        if resp.status_code >= 400:
            logger.warning(
                "Supabase FinOps query returned HTTP %d for app_id=%s",
                resp.status_code,
                safe_app_id,
            )
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "error": f"http_status:{resp.status_code}",
            }

        try:
            rows = resp.json()
        except ValueError:
            logger.warning("Supabase FinOps query returned invalid JSON for app_id=%s", safe_app_id)
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "error": "invalid_json",
            }

        if not isinstance(rows, list):
            return {
                "status": "error",
                "configured": True,
                "app_id": safe_app_id,
                "error": "unexpected_payload",
            }

        paid_orders_count = 0
        gross_usd = 0.0
        refund_usd = 0.0
        net_usd = 0.0
        payment_fee_usd = 0.0

        for row in rows:
            if not isinstance(row, dict):
                continue
            row_orders = int(row.get("paid_orders_count") or row.get("paid_orders") or 0)
            row_gross = float(row.get("gross_usd") or 0.0)
            row_refund = float(row.get("refund_usd") or 0.0)
            row_net = (
                float(row["net_usd"])
                if row.get("net_usd") is not None
                else (row_gross - row_refund)
            )

            paid_orders_count += row_orders
            gross_usd += row_gross
            refund_usd += row_refund
            net_usd += row_net

            if row.get("payment_fee_usd") is not None:
                payment_fee_usd += float(row["payment_fee_usd"])
            else:
                rail = str(row.get("rail") or row.get("payment_rail") or "")
                payment_fee_usd += estimate_rail_fee_usd(rail, row_gross, row_orders)

        return {
            "status": "ok",
            "configured": True,
            "app_id": safe_app_id,
            "window_days": days,
            "start_day": start_day,
            "rows_count": len(rows),
            "paid_orders_count": paid_orders_count,
            "gross_usd": round(gross_usd, 4),
            "refund_usd": round(refund_usd, 4),
            "net_usd": round(net_usd, 4),
            "payment_fee_usd": round(payment_fee_usd, 4),
        }

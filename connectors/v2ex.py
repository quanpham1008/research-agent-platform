"""V2EX connector: topic discovery via web_providers (site:v2ex.com) + public v1 JSON API."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Awaitable, Callable

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)
from connectors.web_providers import WebProviderClient

V2EX_TOPIC_API = "https://www.v2ex.com/api/topics/show.json"
V2EX_REPLIES_API = "https://www.v2ex.com/api/replies/show.json"
_TOPIC_ID_RE = re.compile(r"v2ex\.com/t/(\d+)")


def _parse_json_list(
    resp: httpx.Response, *, source: str
) -> tuple[list[Any] | None, ConnectorError | None]:
    """Parse JSON response body into a list, returning TRANSIENT on invalid payloads."""
    try:
        data = resp.json()
    except ValueError as exc:
        return None, ConnectorError("TRANSIENT", True, f"{source} invalid JSON: {exc}")
    if not isinstance(data, list):
        return None, ConnectorError("TRANSIENT", True, f"{source} unexpected JSON payload")
    return data, None


def _parse_unix_ts(val: Any) -> datetime | None:
    if val is None:
        return None
    try:
        return datetime.fromtimestamp(int(val), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


class V2exConnector(Connector):
    """Collects V2EX topics and replies discovered via web search and public v1 API."""

    name = "v2ex"
    markets = frozenset({"cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self,
        settings: Settings,
        *,
        providers: WebProviderClient | None = None,
        http_client: httpx.AsyncClient | None = None,
        on_web_quota: Callable[[int], Awaitable[None]] | None = None,
        on_web_exhausted: Callable[[], Awaitable[None]] | None = None,
        get_web_budget: Callable[[], Awaitable[int]] | None = None,
    ) -> None:
        self.settings = settings
        self._providers = providers or WebProviderClient(settings, http_client=http_client)
        self._http_client = http_client
        self._on_web_quota = on_web_quota
        self._on_web_exhausted = on_web_exhausted
        self._get_web_budget = get_web_budget

    def is_configured(self, settings: Settings) -> bool:
        return self._providers.has_any_search_key(settings)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No V2EX quota budget remaining")
            )
        if query.limit <= 0:
            return ConnectorResult(items=[], quota_used=0)

        web_budget: int | None = None
        if self._get_web_budget is not None:
            web_budget = await self._get_web_budget()
            if web_budget <= 0:
                return ConnectorResult(items=[], quota_used=0, error=None)

        sr = await self._providers.search(
            f"site:v2ex.com/t {query.text}",
            max_results=5,
            max_budget=web_budget,
        )
        if self._on_web_quota and sr.quota_used:
            await self._on_web_quota(sr.quota_used)
        if sr.error is not None:
            if sr.error.kind == "QUOTA_EXHAUSTED":
                if self._on_web_exhausted is not None:
                    await self._on_web_exhausted()
                return ConnectorResult(
                    items=[],
                    quota_used=0,
                    error=ConnectorError("QUOTA_EXHAUSTED", False, sr.error.message),
                )
            return ConnectorResult(quota_used=0, error=sr.error)

        topic_ids: list[str] = []
        for hit in sr.hits:
            m = _TOPIC_ID_RE.search(hit.url)
            if m and m.group(1) not in topic_ids:
                topic_ids.append(m.group(1))

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for tid in topic_ids:
                if len(items) >= query.limit or quota_used + 1 > budget:
                    break
                quota_used += 1
                try:
                    t_resp = await client.get(V2EX_TOPIC_API, params={"id": tid})
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"V2EX topic error: {exc}"),
                    )
                if t_resp.status_code == 429:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "V2EX 429"),
                    )
                if detect_block_page(
                    t_resp.status_code, t_resp.text, t_resp.headers.get("content-type", "")
                ):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError(
                            "BLOCKED", False, f"V2EX blocked ({t_resp.status_code})"
                        ),
                    )
                if t_resp.status_code >= 500:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"V2EX {t_resp.status_code}"),
                    )
                if t_resp.status_code != 200:
                    continue

                topics, json_err = _parse_json_list(t_resp, source="V2EX topic")
                if json_err is not None or topics is None:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=json_err,
                    )
                if not topics or not isinstance(topics[0], dict):
                    continue
                t = topics[0]
                topic_pid = f"topic:{tid}"
                t_pub = _parse_unix_ts(t.get("created"))
                if t_pub and (newest is None or t_pub > newest):
                    newest = t_pub
                if topic_pid not in seen:
                    member = t.get("member")
                    items.append(
                        ItemDraft(
                            platform="v2ex",
                            platform_item_id=topic_pid,
                            kind="post",
                            url=str(t.get("url") or f"https://www.v2ex.com/t/{tid}"),
                            title=str(t.get("title") or ""),
                            text=str(t.get("content") or t.get("title") or "")[:8000],
                            lang="zh",
                            author_raw=(member.get("username") if isinstance(member, dict) else None),
                            published_at=t_pub,
                            engagement={"replies": int(t.get("replies") or 0)},
                        )
                    )

                if len(items) >= query.limit or quota_used + 1 > budget:
                    break
                quota_used += 1
                try:
                    r_resp = await client.get(V2EX_REPLIES_API, params={"topic_id": tid})
                except httpx.HTTPError:
                    continue
                if r_resp.status_code == 429:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "V2EX replies 429"),
                    )
                if detect_block_page(
                    r_resp.status_code, r_resp.text, r_resp.headers.get("content-type", "")
                ):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, "V2EX replies blocked"),
                    )
                if r_resp.status_code != 200:
                    continue

                replies, r_err = _parse_json_list(r_resp, source="V2EX replies")
                if r_err is not None or replies is None:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=r_err,
                    )

                for rep in replies:
                    if not isinstance(rep, dict):
                        continue
                    rid = f"reply:{rep.get('id')}"
                    if rid in seen:
                        continue
                    r_pub = _parse_unix_ts(rep.get("created"))
                    if r_pub and (newest is None or r_pub > newest):
                        newest = r_pub
                    member = rep.get("member")
                    items.append(
                        ItemDraft(
                            platform="v2ex",
                            platform_item_id=rid,
                            kind="comment",
                            parent_id=topic_pid,
                            url=f"https://www.v2ex.com/t/{tid}#r_{rep.get('id')}",
                            title="",
                            text=str(rep.get("content") or "")[:8000],
                            lang="zh",
                            author_raw=(member.get("username") if isinstance(member, dict) else None),
                            published_at=r_pub,
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)

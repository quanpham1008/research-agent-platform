"""YouTube Data API v3 connector (search.list = 100 units, commentThreads.list = 1 unit)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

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

YT_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YT_COMMENTS_URL = "https://www.googleapis.com/youtube/v3/commentThreads"
SEARCH_UNIT_COST = 100
COMMENT_UNIT_COST = 1
MAX_VIDEOS_PER_QUERY = 5

_MARKET_REGION = {"vn": "VN", "us": "US", "cn": "TW"}


def _as_dict(val: Any) -> dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _as_utc(dt: datetime | None) -> datetime | None:
    """Normalize a naive or aware datetime to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return _as_utc(datetime.fromisoformat(ts.replace("Z", "+00:00")))
    except ValueError:
        return None


def _error_reason(resp: httpx.Response) -> str:
    try:
        payload = resp.json()
        if not isinstance(payload, dict):
            return ""
        errs = _as_dict(payload.get("error")).get("errors") or []
        if isinstance(errs, list) and errs and isinstance(errs[0], dict):
            return str(errs[0].get("reason") or "")
    except ValueError:
        pass
    return ""


def _parse_json_dict(
    resp: httpx.Response, *, source: str
) -> tuple[dict[str, Any] | None, ConnectorError | None]:
    """Parse JSON body safely, returning TRANSIENT ConnectorError on invalid or non-dict payloads."""
    try:
        data = resp.json()
    except ValueError as exc:
        return None, ConnectorError("TRANSIENT", True, f"{source} invalid JSON: {exc}")
    if not isinstance(data, dict):
        return None, ConnectorError("TRANSIENT", True, f"{source} unexpected JSON payload")
    return data, None


def _classify_search_http_error(resp: httpx.Response) -> ConnectorError:
    """Map non-200 YouTube search.list responses to ConnectorError."""
    reason = _error_reason(resp)
    if reason in ("quotaExceeded", "dailyLimitExceeded"):
        return ConnectorError("QUOTA_EXHAUSTED", False, f"YouTube {reason}")
    if resp.status_code in (401, 403):
        content_type = resp.headers.get("content-type", "")
        if resp.status_code == 403 and (
            detect_block_page(200, resp.text, content_type)
            or "text/html" in content_type.lower()
            or resp.text.lstrip().startswith("<")
        ):
            return ConnectorError("BLOCKED", False, "YouTube search blocked (403)")
        return ConnectorError("AUTH", False, f"YouTube auth error ({reason or resp.status_code})")
    if resp.status_code == 429:
        return ConnectorError("RATE_LIMITED", True, "YouTube 429")
    if resp.status_code >= 500:
        return ConnectorError("TRANSIENT", True, f"YouTube {resp.status_code}")
    return ConnectorError("BAD_QUERY", False, f"YouTube {resp.status_code}")


class YouTubeConnector(Connector):
    """Collects YouTube videos and recent top-level comments via Data API v3."""

    name = "youtube"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="unit", limit=10_000, period="day", requires_key=True)
    min_delay_seconds = 0.2

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.youtube_api_key)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        api_key = self.settings.youtube_api_key
        if not api_key:
            return ConnectorResult(
                error=ConnectorError("AUTH", False, "YOUTUBE_API_KEY not configured")
            )
        if budget < SEARCH_UNIT_COST:
            return ConnectorResult(
                error=ConnectorError(
                    "QUOTA_EXHAUSTED",
                    False,
                    f"Budget {budget} < {SEARCH_UNIT_COST} required for search.list",
                )
            )

        since = _as_utc(query.since)
        params: dict[str, str | int] = {
            "key": api_key,
            "part": "snippet",
            "type": "video",
            "order": "date",
            "q": query.text,
            "maxResults": MAX_VIDEOS_PER_QUERY,
            "relevanceLanguage": query.lang,
            "regionCode": _MARKET_REGION.get(query.market, "US"),
        }
        if since is not None:
            params["publishedAfter"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        if query.page_token:
            params["pageToken"] = query.page_token

        items: list[ItemDraft] = []
        newest = since
        seen = set(query.last_seen_ids)
        quota_used = 0

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            quota_used += SEARCH_UNIT_COST
            try:
                resp = await client.get(YT_SEARCH_URL, params=params)
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=quota_used,
                    error=ConnectorError("TRANSIENT", True, f"YouTube search error: {exc}"),
                )

            if resp.status_code != 200:
                return ConnectorResult(
                    quota_used=quota_used,
                    error=_classify_search_http_error(resp),
                )

            if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
                return ConnectorResult(
                    quota_used=quota_used,
                    error=ConnectorError("BLOCKED", False, "YouTube search blocked"),
                )

            data, json_err = _parse_json_dict(resp, source="YouTube search")
            if json_err is not None or data is None:
                return ConnectorResult(quota_used=quota_used, error=json_err)

            next_token = data.get("nextPageToken")
            video_ids: list[str] = []
            raw_items = data.get("items")
            for raw in raw_items if isinstance(raw_items, list) else []:
                if not isinstance(raw, dict):
                    continue
                vid = str(_as_dict(raw.get("id")).get("videoId") or "")
                if not vid:
                    continue
                snippet = _as_dict(raw.get("snippet"))
                pub = _parse_iso(snippet.get("publishedAt"))
                if pub and (newest is None or pub > newest):
                    newest = pub
                video_ids.append(vid)
                if vid not in seen:
                    items.append(
                        ItemDraft(
                            platform="youtube",
                            platform_item_id=vid,
                            kind="video",
                            url=f"https://www.youtube.com/watch?v={vid}",
                            title=str(snippet.get("title") or ""),
                            text=str(snippet.get("description") or snippet.get("title") or "")[:8000],
                            lang=query.lang,
                            author_raw=snippet.get("channelTitle"),
                            published_at=pub,
                        )
                    )

            for vid in video_ids:
                if len(items) >= query.limit:
                    break
                if quota_used + COMMENT_UNIT_COST > budget:
                    break
                quota_used += COMMENT_UNIT_COST
                try:
                    c_resp = await client.get(
                        YT_COMMENTS_URL,
                        params={
                            "key": api_key,
                            "part": "snippet",
                            "videoId": vid,
                            "order": "time",
                            "maxResults": min(100, max(1, query.limit - len(items))),
                        },
                    )
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        next_page_token=next_token,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"YouTube comments error: {exc}"),
                    )
                if c_resp.status_code == 403:
                    reason = _error_reason(c_resp)
                    if reason == "commentsDisabled":
                        continue
                    if reason in ("quotaExceeded", "dailyLimitExceeded"):
                        return ConnectorResult(
                            items=items,
                            next_page_token=next_token,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("QUOTA_EXHAUSTED", False, f"YouTube {reason}"),
                        )
                    continue
                if c_resp.status_code != 200:
                    continue

                if detect_block_page(
                    c_resp.status_code, c_resp.text, c_resp.headers.get("content-type", "")
                ):
                    return ConnectorResult(
                        items=items,
                        next_page_token=next_token,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, "YouTube comments blocked"),
                    )

                c_data, c_err = _parse_json_dict(c_resp, source="YouTube comments")
                if c_err is not None or c_data is None:
                    return ConnectorResult(
                        items=items,
                        next_page_token=next_token,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=c_err,
                    )

                raw_threads = c_data.get("items")
                for thread in raw_threads if isinstance(raw_threads, list) else []:
                    if not isinstance(thread, dict):
                        continue
                    thread_snip = _as_dict(thread.get("snippet"))
                    top = _as_dict(thread_snip.get("topLevelComment"))
                    cid = str(top.get("id") or thread.get("id") or "")
                    if not cid or cid in seen:
                        continue
                    csnip = _as_dict(top.get("snippet"))
                    pub = _parse_iso(csnip.get("publishedAt"))
                    if since and pub and pub <= since:
                        continue
                    if pub and (newest is None or pub > newest):
                        newest = pub
                    items.append(
                        ItemDraft(
                            platform="youtube",
                            platform_item_id=cid,
                            kind="comment",
                            parent_id=vid,
                            url=f"https://www.youtube.com/watch?v={vid}&lc={cid}",
                            title="",
                            text=str(csnip.get("textOriginal") or "")[:8000],
                            lang=query.lang,
                            author_raw=csnip.get("authorDisplayName"),
                            published_at=pub,
                            engagement={
                                "likes": int(csnip.get("likeCount") or 0),
                                "replies": int(thread_snip.get("totalReplyCount") or 0),
                            },
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(
            items=items,
            next_page_token=next_token,
            newest_seen=newest,
            quota_used=quota_used,
        )

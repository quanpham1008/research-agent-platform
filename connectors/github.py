"""GitHub Issues search connector (opt-in per watch)."""

from __future__ import annotations

from datetime import datetime, timezone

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

GITHUB_ISSUES_SEARCH = "https://api.github.com/search/issues"


def _build_issue_query(query: str) -> str:
    if "is:issue" in query or "is:pull-request" in query or "is:pr" in query:
        return query
    return f"{query} is:issue"


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


class GitHubIssuesConnector(Connector):
    """Collects GitHub issues via the REST Search Issues API."""

    name = "github"
    markets = frozenset({"us"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=5000, period="day", requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No GitHub budget remaining")
            )
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "research-agent-platform/0.1",
        }
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"

        q_str = _build_issue_query(query.text)
        if query.since is not None:
            q_str = f"{q_str} created:>={query.since.strftime('%Y-%m-%d')}"

        params = {
            "q": q_str,
            "sort": "created",
            "order": "desc",
            "per_page": min(query.limit, 50),
        }

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            try:
                resp = await client.get(GITHUB_ISSUES_SEARCH, params=params, headers=headers)
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"GitHub HTTP error: {exc}"),
                )
        finally:
            if close_after:
                await client.aclose()

        content_type = resp.headers.get("content-type", "")
        if resp.status_code == 401:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("AUTH", False, "GitHub token unauthorized (401)"),
            )
        if resp.status_code in (403, 429):
            rem = resp.headers.get("x-ratelimit-remaining")
            if resp.status_code == 429 or rem == "0" or "rate limit" in resp.text.lower():
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("RATE_LIMITED", True, f"GitHub rate limited ({resp.status_code})"),
                )
            if (
                detect_block_page(200, resp.text, content_type)
                or "text/html" in content_type.lower()
                or resp.text.lstrip().startswith("<")
            ):
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("BLOCKED", False, f"GitHub block page ({resp.status_code})"),
                )
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("AUTH", False, f"GitHub forbidden ({resp.status_code})"),
            )
        if resp.status_code == 422:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BAD_QUERY", False, f"GitHub 422: {resp.text[:200]}"),
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"GitHub server error {resp.status_code}"),
            )
        if detect_block_page(resp.status_code, resp.text, content_type):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, "GitHub block page"),
            )
        if resp.status_code >= 400:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BAD_QUERY", False, f"GitHub HTTP {resp.status_code}"),
            )

        try:
            data = resp.json()
        except ValueError as exc:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"GitHub invalid JSON: {exc}"),
            )
        if not isinstance(data, dict):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, "GitHub unexpected JSON payload"),
            )

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        for raw in data.get("items", []):
            iid = str(raw.get("id") or "")
            if not iid or iid in seen:
                continue
            pub = _parse_iso(raw.get("created_at"))
            if pub and (newest is None or pub > newest):
                newest = pub
            reactions = raw.get("reactions") or {}
            user = raw.get("user") or {}
            items.append(
                ItemDraft(
                    platform="github",
                    platform_item_id=iid,
                    kind="issue",
                    url=str(raw.get("html_url") or ""),
                    title=str(raw.get("title") or ""),
                    text=str(raw.get("body") or raw.get("title") or "")[:8000],
                    lang="en",
                    author_raw=user.get("login"),
                    published_at=pub,
                    engagement={
                        "likes": int(reactions.get("total_count") or 0),
                        "replies": int(raw.get("comments") or 0),
                    },
                    meta={"labels": [lb.get("name") for lb in raw.get("labels", []) if isinstance(lb, dict)]},
                )
            )
        return ConnectorResult(items=items, newest_seen=newest, quota_used=1)

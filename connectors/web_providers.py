"""Multi-provider web search (Tavily -> Firecrawl -> Serper -> SerpApi) and page reader (Firecrawl -> Jina)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.config.settings import Settings
from connectors.base import ConnectorError, detect_block_page

BLOCKED_SCRAPE_DOMAINS: frozenset[str] = frozenset(
    {"reddit.com", "facebook.com", "linkedin.com", "xiaohongshu.com"}
)
USER_AGENT = "research-agent-platform/0.1"

# Mapping: provider -> (list_key, url_key, title_key, snippet_keys)
_SEARCH_HIT_FIELDS: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    "tavily": ("results", "url", "title", ("content",)),
    "firecrawl": ("data", "url", "title", ("description", "markdown")),
    "serper": ("organic", "link", "title", ("snippet",)),
    "serpapi": ("organic_results", "link", "title", ("snippet",)),
}
_SEARCH_UNIT_COST: dict[str, int] = {
    "tavily": 1,
    "firecrawl": 2,
    "serper": 1,
    "serpapi": 1,
}


def is_blocked_scrape_domain(url: str) -> bool:
    """Return True if the URL host matches or is a subdomain of a blocked scrape domain."""
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if not host:
        return True
    for dom in BLOCKED_SCRAPE_DOMAINS:
        if host == dom or host.endswith(f".{dom}"):
            return True
    return False


def _parse_json_dict(
    resp: httpx.Response, *, source: str
) -> tuple[dict[str, Any] | None, ConnectorError | None]:
    """Parse JSON response body into a dict, returning TRANSIENT on invalid payloads."""
    try:
        data = resp.json()
    except ValueError as exc:
        return None, ConnectorError("TRANSIENT", True, f"{source} invalid JSON: {exc}")
    if not isinstance(data, dict):
        return None, ConnectorError("TRANSIENT", True, f"{source} unexpected JSON payload")
    return data, None


@dataclass
class SearchHit:
    url: str
    title: str
    snippet: str
    published_at: datetime | None = None


@dataclass
class SearchResponse:
    hits: list[SearchHit] = field(default_factory=list)
    provider: str | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


@dataclass
class ScrapeResponse:
    markdown: str | None = None
    provider: str | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


class WebProviderClient:
    """Client orchestrating fallback web search providers and robots-checked page scraping."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        self._robots_cache: dict[str, RobotFileParser | None] = {}

    @staticmethod
    def _provider_key_for(settings: Settings, name: str) -> str | None:
        return {
            "tavily": settings.tavily_api_key,
            "firecrawl": settings.firecrawl_api_key,
            "serper": settings.serper_api_key,
            "serpapi": settings.serpapi_api_key,
        }.get(name)

    def _provider_key(self, name: str) -> str | None:
        return self._provider_key_for(self.settings, name)

    def has_any_search_key(self, settings: Settings | None = None) -> bool:
        target = settings or self.settings
        return any(
            bool(self._provider_key_for(target, p))
            for p in target.web_search_provider_list()
        )

    async def search(
        self,
        query: str,
        *,
        max_results: int = 10,
        max_budget: int | None = None,
    ) -> SearchResponse:
        providers = self.settings.web_search_provider_list()
        last_error: ConnectorError | None = None
        total_quota = 0
        any_configured = False
        skipped_for_budget = False

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for name in providers:
                key = self._provider_key(name)
                if not key:
                    continue
                any_configured = True
                unit_cost = _SEARCH_UNIT_COST.get(name, 1)
                if max_budget is not None and total_quota + unit_cost > max_budget:
                    skipped_for_budget = True
                    continue
                res = await self._search_single(client, name, key, query, max_results)
                total_quota += res.quota_used
                if res.error is None:
                    res.quota_used = total_quota
                    return res
                last_error = res.error
                # Fall through to next provider on quota/rate-limit/auth/transient errors.
                if res.error.kind in ("QUOTA_EXHAUSTED", "RATE_LIMITED", "AUTH", "TRANSIENT"):
                    continue
                return SearchResponse(quota_used=total_quota, error=res.error)
        finally:
            if close_after:
                await client.aclose()

        if last_error is not None:
            return SearchResponse(quota_used=total_quota, error=last_error)
        if skipped_for_budget and any_configured:
            return SearchResponse(hits=[], quota_used=total_quota, error=None)
        return SearchResponse(
            quota_used=total_quota,
            error=ConnectorError("AUTH", False, "No configured web search providers"),
        )

    async def _search_single(
        self,
        client: httpx.AsyncClient,
        name: str,
        key: str,
        query: str,
        max_results: int,
    ) -> SearchResponse:
        unit_cost = _SEARCH_UNIT_COST.get(name, 1)
        try:
            if name == "tavily":
                resp = await client.post(
                    "https://api.tavily.com/search",
                    json={"api_key": key, "query": query, "max_results": max_results},
                )
            elif name == "firecrawl":
                resp = await client.post(
                    "https://api.firecrawl.dev/v1/search",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"query": query, "limit": max_results},
                )
            elif name == "serper":
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": key},
                    json={"q": query, "num": max_results},
                )
            elif name == "serpapi":
                resp = await client.get(
                    "https://serpapi.com/search.json",
                    params={"q": query, "api_key": key, "num": max_results},
                )
            else:
                return SearchResponse(
                    error=ConnectorError("BAD_QUERY", False, f"Unknown search provider: {name}")
                )
        except httpx.HTTPError as exc:
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("TRANSIENT", True, f"{name} HTTP error: {exc}"),
            )

        if resp.status_code in (402, 429):
            body_lower = resp.text.lower()
            is_quota = (
                resp.status_code == 402
                or "quota" in body_lower
                or "credit" in body_lower
            )
            kind = "QUOTA_EXHAUSTED" if is_quota else "RATE_LIMITED"
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError(kind, kind == "RATE_LIMITED", f"{name} HTTP {resp.status_code}"),
            )
        if resp.status_code in (401, 403):
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("AUTH", False, f"{name} auth error ({resp.status_code})"),
            )
        if resp.status_code >= 500:
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("TRANSIENT", True, f"{name} {resp.status_code}"),
            )
        if resp.status_code >= 400:
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("BAD_QUERY", False, f"{name} {resp.status_code}"),
            )

        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("BLOCKED", False, f"{name} blocked"),
            )

        data, json_err = _parse_json_dict(resp, source=name)
        if json_err is not None or data is None:
            return SearchResponse(quota_used=unit_cost, error=json_err)

        list_key, url_key, title_key, snippet_keys = _SEARCH_HIT_FIELDS[name]
        raw_hits = data.get(list_key)
        hits: list[SearchHit] = []
        for entry in raw_hits if isinstance(raw_hits, list) else []:
            if not isinstance(entry, dict):
                continue
            url = entry.get(url_key)
            if not url:
                continue
            snippet = next((entry.get(k) for k in snippet_keys if entry.get(k)), "") or ""
            hits.append(
                SearchHit(
                    url=str(url),
                    title=str(entry.get(title_key) or ""),
                    snippet=str(snippet),
                )
            )

        return SearchResponse(hits=hits[:max_results], provider=name, quota_used=unit_cost)

    async def is_allowed_by_robots(self, url: str) -> bool:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots_cache:
            client = self._http_client or httpx.AsyncClient(timeout=10.0, follow_redirects=True)
            close_after = self._http_client is None
            rp: RobotFileParser | None = None
            try:
                r = await client.get(
                    f"{origin}/robots.txt",
                    headers={"User-Agent": USER_AGENT},
                    follow_redirects=True,
                )
                if r.status_code == 200:
                    rp = RobotFileParser()
                    rp.parse(r.text.splitlines())
                elif r.status_code in (401, 403):
                    # RFC 9309: treat 401/403 on robots.txt conservatively as disallow-all.
                    rp = RobotFileParser()
                    rp.disallow_all = True
            except httpx.HTTPError:
                rp = None
            finally:
                if close_after:
                    await client.aclose()
            self._robots_cache[origin] = rp

        cached = self._robots_cache[origin]
        if cached is None:
            return True
        return cached.can_fetch(USER_AGENT, url)

    async def scrape_page(self, url: str) -> ScrapeResponse:
        if is_blocked_scrape_domain(url):
            return ScrapeResponse(
                error=ConnectorError("BLOCKED", False, f"Domain in scrape blocklist: {url}")
            )
        if not await self.is_allowed_by_robots(url):
            return ScrapeResponse(
                error=ConnectorError("BLOCKED", False, f"Disallowed by robots.txt: {url}")
            )

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        quota_used = 0
        try:
            if self.settings.firecrawl_api_key:
                quota_used += 1
                try:
                    resp = await client.post(
                        "https://api.firecrawl.dev/v1/scrape",
                        headers={"Authorization": f"Bearer {self.settings.firecrawl_api_key}"},
                        json={"url": url, "formats": ["markdown"]},
                    )
                    if resp.status_code == 200:
                        if detect_block_page(
                            200, resp.text, resp.headers.get("content-type", "")
                        ):
                            return ScrapeResponse(
                                quota_used=quota_used,
                                error=ConnectorError(
                                    "BLOCKED", False, "Block page in scraped content"
                                ),
                            )
                        payload, json_err = _parse_json_dict(resp, source="firecrawl")
                        if json_err is not None or payload is None:
                            return ScrapeResponse(quota_used=quota_used, error=json_err)
                        fc_data = payload.get("data")
                        md = str(
                            (fc_data.get("markdown") if isinstance(fc_data, dict) else None) or ""
                        )
                        if detect_block_page(200, md):
                            return ScrapeResponse(
                                quota_used=quota_used,
                                error=ConnectorError(
                                    "BLOCKED", False, "Block page in scraped content"
                                ),
                            )
                        return ScrapeResponse(
                            markdown=md[:12000], provider="firecrawl", quota_used=quota_used
                        )
                except httpx.HTTPError:
                    pass

            # Fallback: Jina Reader
            headers = {"User-Agent": USER_AGENT}
            if self.settings.jina_api_key:
                headers["Authorization"] = f"Bearer {self.settings.jina_api_key}"
            try:
                j_resp = await client.get(f"https://r.jina.ai/{url}", headers=headers)
            except httpx.HTTPError as exc:
                return ScrapeResponse(
                    quota_used=quota_used,
                    error=ConnectorError("TRANSIENT", True, f"Jina HTTP error: {exc}"),
                )
            if j_resp.status_code == 200:
                if detect_block_page(
                    200, j_resp.text, j_resp.headers.get("content-type", "")
                ):
                    return ScrapeResponse(
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, "Block page from Jina Reader"),
                    )
                return ScrapeResponse(
                    markdown=j_resp.text[:12000], provider="jina", quota_used=quota_used
                )
            if j_resp.status_code == 429:
                return ScrapeResponse(
                    quota_used=quota_used,
                    error=ConnectorError("RATE_LIMITED", True, "Jina Reader 429"),
                )
            if j_resp.status_code >= 500:
                return ScrapeResponse(
                    quota_used=quota_used,
                    error=ConnectorError("TRANSIENT", True, f"Jina Reader {j_resp.status_code}"),
                )
            return ScrapeResponse(
                quota_used=quota_used,
                error=ConnectorError("BLOCKED", False, f"Jina Reader HTTP {j_resp.status_code}"),
            )
        finally:
            if close_after:
                await client.aclose()

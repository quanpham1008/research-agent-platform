"""Automatic Niche Scout: probes multiple solo-app niches on App Store dissatisfaction + Google Trends."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import math

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.google_trends import TrendCheck, fetch_google_trend
from app.config.settings import Settings
from connectors.app_store import AppStoreConnector
from connectors.base import Query
from persistence.models.corpus import WatchKeywords


@dataclass(frozen=True)
class CandidateNiche:
    slug: str
    name: str
    description: str
    vi_keyword: str
    en_keyword: str
    zh_keyword: str
    trends_vi: str
    trends_en: str


CANDIDATE_NICHES: tuple[CandidateNiche, ...] = (
    CandidateNiche(
        slug="calorie-meal-tracker",
        name="Calorie, Diet & Meal Tracking Apps",
        description="Pain points in calorie counting, barcode/photo food logging, VN/CN/US nutrition databases, and diet tracking apps",
        vi_keyword="tính calo",
        en_keyword="calorie tracker",
        zh_keyword="热量记录 app",
        trends_vi="tính calo",
        trends_en="calorie tracker",
    ),
    CandidateNiche(
        slug="habit-focus-timer",
        name="Habit Tracker & Pomodoro Focus Timer Apps",
        description="Pain points in habit building, streak tracking, Pomodoro timers, app blockers, and daily routine apps",
        vi_keyword="theo dõi thói quen",
        en_keyword="habit tracker",
        zh_keyword="习惯打卡 app",
        trends_vi="quản lý thời gian",
        trends_en="habit tracker",
    ),
    CandidateNiche(
        slug="pdf-doc-scanner",
        name="PDF & Document Scanner / OCR Apps",
        description="Pain points in mobile document scanning, PDF signing/exporting, watermarks, OCR accuracy, and scanner paywalls",
        vi_keyword="scan tài liệu",
        en_keyword="pdf scanner",
        zh_keyword="扫描全能王 替代",
        trends_vi="scan pdf",
        trends_en="pdf scanner",
    ),
    CandidateNiche(
        slug="vocab-flashcards",
        name="Language Vocabulary & Flashcard Learning Apps",
        description="Pain points in spaced repetition flashcards, vocabulary building, pronunciation, offline decks, and language apps",
        vi_keyword="học từ vựng tiếng anh",
        en_keyword="flashcards app",
        zh_keyword="背单词 app",
        trends_vi="học từ vựng",
        trends_en="flashcard app",
    ),
    CandidateNiche(
        slug="sleep-alarm-tracker",
        name="Sleep Tracker, Smart Alarm & White Noise Apps",
        description="Pain points in sleep tracking, loud/smart alarms, white noise, battery drain, and subscription paywalls",
        vi_keyword="theo dõi giấc ngủ",
        en_keyword="sleep tracker",
        zh_keyword="睡眠监测 app",
        trends_vi="theo dõi giấc ngủ",
        trends_en="sleep tracker",
    ),
)


@dataclass
class NicheProbeScore:
    niche: CandidateNiche
    apps_found: int
    total_ratings: int
    avg_rating: float | None
    reviews_sampled: int
    low_star_reviews: int
    dissatisfaction_pct: float
    trend_vn: TrendCheck
    trend_us: TrendCheck
    scout_score: float
    top_pain_preview: list[str] = field(default_factory=list)


async def _probe_single_niche(
    niche: CandidateNiche,
    settings: Settings,
    db: AsyncIOMotorDatabase | None,
    http_client: httpx.AsyncClient,
) -> NicheProbeScore:
    conn = AppStoreConnector(settings, http_client=http_client)
    # Sample top apps & recent reviews in both VN and US quickly
    res_vn, res_us, tr_vn, tr_us = await asyncio.gather(
        conn.collect(
            Query(watch_id=niche.slug, text=niche.vi_keyword, lang="vi", market="vn", limit=90),
            budget=15,
        ),
        conn.collect(
            Query(watch_id=niche.slug, text=niche.en_keyword, lang="en", market="us", limit=90),
            budget=15,
        ),
        fetch_google_trend(niche.trends_vi, "VN", settings, db=db, http_client=http_client),
        fetch_google_trend(niche.trends_en, "US", settings, db=db, http_client=http_client),
    )

    all_items = res_vn.items + res_us.items
    listings = [it for it in all_items if it.kind == "app_listing"]
    reviews = [it for it in all_items if it.kind == "review"]
    low_revs = [
        r
        for r in reviews
        if isinstance(r.engagement.get("rating"), (int, float))
        and r.engagement["rating"] <= 3
    ]

    ratings = [
        float(a.engagement["rating"])
        for a in listings
        if isinstance(a.engagement.get("rating"), (int, float))
    ]
    total_rating_count = sum(
        int(a.engagement.get("rating_count") or 0) for a in listings
    )
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None
    dissat_pct = round((len(low_revs) / len(reviews)) * 100.0, 1) if reviews else 0.0

    # Composite scout score (0..100):
    # - 45% dissatisfaction rate (higher 1-3★ review share = bigger gap in incumbents)
    # - 25% proven market size (log of rating_count across top apps)
    # - 30% Google Trends demand & momentum (VN + US)
    dissat_component = min(45.0, (dissat_pct / 60.0) * 45.0)
    size_component = min(25.0, (math.log10(max(10, total_rating_count)) / 6.5) * 25.0)

    trend_pts = 0.0
    for tr in (tr_vn, tr_us):
        if tr.direction == "rising":
            trend_pts += 15.0
        elif tr.direction == "steady":
            trend_pts += 11.0
        elif tr.direction == "declining":
            trend_pts += 6.0
        elif tr.direction == "low_volume":
            trend_pts += 3.0
        else:
            trend_pts += 7.5

    scout_score = round(dissat_component + size_component + trend_pts, 1)

    previews = [
        " ".join(f"{r.title}: {r.text}".replace("\r", " ").replace("\n", " ").split())[:140]
        for r in sorted(
            low_revs,
            key=lambda x: (-(x.engagement.get("rating") or 3), len(x.text or "")),
            reverse=True,
        )[:3]
    ]

    return NicheProbeScore(
        niche=niche,
        apps_found=len(listings),
        total_ratings=total_rating_count,
        avg_rating=avg_rating,
        reviews_sampled=len(reviews),
        low_star_reviews=len(low_revs),
        dissatisfaction_pct=dissat_pct,
        trend_vn=tr_vn,
        trend_us=tr_us,
        scout_score=scout_score,
        top_pain_preview=previews,
    )


async def scout_best_niche(
    settings: Settings,
    db: AsyncIOMotorDatabase | None = None,
    *,
    candidates: tuple[CandidateNiche, ...] = CANDIDATE_NICHES,
) -> list[NicheProbeScore]:
    """Probe all candidate niches concurrently and return them ranked best-first."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        scores = await asyncio.gather(
            *(_probe_single_niche(c, settings, db, client) for c in candidates)
        )
    ranked = sorted(scores, key=lambda s: s.scout_score, reverse=True)
    return ranked


def watch_keywords_for_niche(niche: CandidateNiche) -> WatchKeywords:
    return WatchKeywords(
        vi=[niche.vi_keyword],
        en=[niche.en_keyword],
        zh=[niche.zh_keyword],
    )

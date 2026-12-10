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


MICRO_NICHES: tuple[CandidateNiche, ...] = (
    CandidateNiche(
        slug="landlord-rental",
        name="Small Landlord & Room Rental Management Apps",
        description="Small landlords (5-30 rooms) tracking electricity/water meters, monthly rent invoices, deposits, expiring leases, and unpaid rent reminders",
        vi_keyword="quản lý nhà trọ",
        en_keyword="landlord rent tracker",
        zh_keyword="房东 收租 软件",
        trends_vi="quản lý nhà trọ",
        trends_en="rent tracker app",
    ),
    CandidateNiche(
        slug="med-caregiver",
        name="Medication Reminder & Elderly Caregiver Tracking Apps",
        description="Patients and family caregivers managing multi-drug schedules, missed-dose alerts for elderly parents, blood pressure/glucose logs, and prescription refills",
        vi_keyword="nhắc uống thuốc",
        en_keyword="medication reminder",
        zh_keyword="吃药提醒 app",
        trends_vi="nhắc uống thuốc",
        trends_en="medication reminder app",
    ),
    CandidateNiche(
        slug="pet-health-log",
        name="Pet Health, Vaccine & Vet Record Tracker Apps",
        description="Pet owners managing vaccination schedules, chronic meds, weight/symptom logs, vet bills, and shared care across family members",
        vi_keyword="chăm sóc thú cưng",
        en_keyword="pet health tracker",
        zh_keyword="宠物 健康 记录 app",
        trends_vi="chăm sóc thú cưng",
        trends_en="pet health app",
    ),
    CandidateNiche(
        slug="shift-work-pay",
        name="Shift Work Hours, Overtime & Paycheck Calculator Apps",
        description="Shift workers, nurses, drivers, and part-time staff tracking rotating shifts, night/OT multipliers, allowances, and verifying monthly paychecks",
        vi_keyword="chấm công tính lương",
        en_keyword="shift work hours tracker",
        zh_keyword="记工时 算工资 app",
        trends_vi="chấm công tính lương",
        trends_en="work hours tracker",
    ),
    CandidateNiche(
        slug="car-maintenance-log",
        name="Vehicle Maintenance, Oil Change & Inspection Log Apps",
        description="Car/motorcycle owners tracking oil changes by km/date, inspection & insurance expiry, fuel economy, repair receipts, and multi-vehicle service history",
        vi_keyword="bảo dưỡng xe",
        en_keyword="car maintenance log",
        zh_keyword="汽车保养 记录 app",
        trends_vi="bảo dưỡng xe máy",
        trends_en="car maintenance app",
    ),
    CandidateNiche(
        slug="warranty-vault",
        name="Warranty & Receipt Expiry Tracker Apps",
        description="Households tracking appliance/electronics warranties, purchase receipts, serial numbers, return windows, and expiry alerts",
        vi_keyword="quản lý bảo hành",
        en_keyword="warranty tracker receipt",
        zh_keyword="保修 记录 app",
        trends_vi="kiểm tra bảo hành",
        trends_en="warranty tracker",
    ),
    CandidateNiche(
        slug="pantry-expiry",
        name="Food, Fridge & Cosmetics Expiry Tracker Apps",
        description="Households and small shops tracking expiry dates of groceries, medicine, and cosmetics with barcode scanning and expiry notifications",
        vi_keyword="hạn sử dụng thực phẩm",
        en_keyword="pantry expiry tracker",
        zh_keyword="临期 提醒 app",
        trends_vi="quản lý tủ lạnh",
        trends_en="food expiration tracker",
    ),
    CandidateNiche(
        slug="baby-care-shared",
        name="Baby Feeding, Sleep & Caregiver Sync Apps",
        description="New parents sharing real-time feeding, pumping, diaper, fever/medicine logs with grandparents and nannies",
        vi_keyword="theo dõi bé sơ sinh",
        en_keyword="baby feeding tracker",
        zh_keyword="宝宝喂养 记录 app",
        trends_vi="chăm sóc trẻ sơ sinh",
        trends_en="baby tracker app",
    ),
)


@dataclass
class BlueOceanNicheScore:
    niche: CandidateNiche
    apps_found: int
    total_ratings: int
    max_app_ratings: int
    avg_rating: float | None
    stale_apps_count: int  # apps not updated in >180 days
    reviews_sampled: int
    low_star_reviews: int
    dissatisfaction_pct: float
    trend_vn: TrendCheck
    trend_us: TrendCheck
    blue_ocean_score: float
    top_app_names: list[str] = field(default_factory=list)


async def _probe_micro_niche(
    niche: CandidateNiche,
    settings: Settings,
    db: AsyncIOMotorDatabase | None,
    http_client: httpx.AsyncClient,
) -> BlueOceanNicheScore:
    from datetime import datetime, timezone

    conn = AppStoreConnector(settings, http_client=http_client)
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

    rating_counts = [int(a.engagement.get("rating_count") or 0) for a in listings]
    total_rating_count = sum(rating_counts)
    max_app_ratings = max(rating_counts) if rating_counts else 0
    ratings = [
        float(a.engagement["rating"])
        for a in listings
        if isinstance(a.engagement.get("rating"), (int, float)) and a.engagement["rating"] > 0
    ]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None
    dissat_pct = round((len(low_revs) / len(reviews)) * 100.0, 1) if reviews else 0.0

    # Count stale / neglected incumbents (last updated > 180 days ago)
    now = datetime.now(timezone.utc)
    stale_count = 0
    for a in listings:
        upd_str = a.meta.get("updated_at")
        if isinstance(upd_str, str) and upd_str:
            try:
                dt = datetime.fromisoformat(upd_str.replace("Z", "+00:00")).astimezone(timezone.utc)
                if (now - dt).days >= 180:
                    stale_count += 1
            except ValueError:
                pass

    # Blue-Ocean Score (0..100):
    # 1. Low Competition / Saturation (30 pts): sweet spot is max incumbent < 150k ratings (not a 1M+ mega-giant)
    if max_app_ratings == 0:
        low_comp_pts = 20.0
    elif max_app_ratings < 20_000:
        low_comp_pts = 30.0
    elif max_app_ratings < 80_000:
        low_comp_pts = 24.0
    elif max_app_ratings < 250_000:
        low_comp_pts = 15.0
    else:
        low_comp_pts = 6.0

    # 2. Incumbent Weakness (35 pts): dissatisfaction rate + low avg rating + stale/abandoned apps
    dissat_pts = min(22.0, (dissat_pct / 50.0) * 22.0)
    low_rating_pts = max(0.0, min(8.0, ((4.7 - (avg_rating or 4.5)) / 0.8) * 8.0))
    stale_pts = min(5.0, stale_count * 1.5)
    weakness_pts = dissat_pts + low_rating_pts + stale_pts

    # 3. Proven Necessity / Demand (35 pts): must have real search demand + real users (total_ratings >= 500)
    has_real_users = 10.0 if total_rating_count >= 500 else (5.0 if total_rating_count >= 50 else 1.0)
    trend_pts = 0.0
    for tr in (tr_vn, tr_us):
        if tr.direction == "rising":
            trend_pts += 12.5
        elif tr.direction == "steady":
            trend_pts += 10.0
        elif tr.direction == "declining":
            trend_pts += 5.5
        elif tr.direction == "low_volume":
            trend_pts += 2.0
        else:
            trend_pts += 5.0
    demand_pts = has_real_users + trend_pts

    score = round(low_comp_pts + weakness_pts + demand_pts, 1)

    return BlueOceanNicheScore(
        niche=niche,
        apps_found=len(listings),
        total_ratings=total_rating_count,
        max_app_ratings=max_app_ratings,
        avg_rating=avg_rating,
        stale_apps_count=stale_count,
        reviews_sampled=len(reviews),
        low_star_reviews=len(low_revs),
        dissatisfaction_pct=dissat_pct,
        trend_vn=tr_vn,
        trend_us=tr_us,
        blue_ocean_score=score,
        top_app_names=[a.title[:30] for a in listings[:4]],
    )


async def scout_underserved_niches(
    settings: Settings,
    db: AsyncIOMotorDatabase | None = None,
    *,
    candidates: tuple[CandidateNiche, ...] = MICRO_NICHES,
) -> list[BlueOceanNicheScore]:
    """Probe underserved vertical micro-niches concurrently and rank by blue-ocean score."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        scores = await asyncio.gather(
            *(_probe_micro_niche(c, settings, db, client) for c in candidates)
        )
    return sorted(scores, key=lambda s: s.blue_ocean_score, reverse=True)

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.config.settings import Settings
from jobs.__main__ import _dispatch, build_parser
from jobs.scheduler import build_scheduler


def test_cli_parser_accepts_collect_and_analyze():
    parser = build_parser()
    args_all = parser.parse_args(["collect"])
    assert args_all.command == "collect"
    assert args_all.watch is None

    args_one = parser.parse_args(["collect", "--watch", "budget-apps"])
    assert args_one.command == "collect"
    assert args_one.watch == "budget-apps"

    args_analyze = parser.parse_args(["analyze"])
    assert args_analyze.command == "analyze"


def test_cli_parser_rejects_unknown_command():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["unknown"])


def test_scheduler_registers_collect_and_analyze_cron_jobs():
    settings = Settings(
        _env_file=None, COLLECT_CRON="0 7 * * *", ANALYZE_CRON="0 6 * * 0"
    )
    sched = build_scheduler(settings)
    jobs = {j.id: j for j in sched.get_jobs()}
    assert set(jobs.keys()) == {
        "collect",
        "analyze",
        "finops_hourly",
        "finops_anomaly_15m",
        "studio_weekly_digest",
    }
    assert str(sched.timezone) == "Asia/Ho_Chi_Minh"
    for job in jobs.values():
        assert str(job.trigger.timezone) == "Asia/Ho_Chi_Minh"
        assert job.max_instances == 1


@pytest.mark.parametrize(
    ("status", "expected_exit"),
    [("done", 0), ("partial", 0), ("failed", 1), ("rate_limited", 1)],
)
async def test_dispatch_collect_exit_code_and_cleanup(
    monkeypatch: pytest.MonkeyPatch, status: str, expected_exit: int
):
    import jobs.__main__ as jobs_main

    closed = False

    async def fake_ensure_indexes(_db):
        return None

    async def fake_run_collect(_settings, _db, watch_slug=None):
        assert watch_slug == "vn-test"
        return SimpleNamespace(status=status, stats={}, error=None)

    async def fake_close_client():
        nonlocal closed
        closed = True

    monkeypatch.setattr(jobs_main, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(jobs_main, "get_db", lambda _s: object())
    monkeypatch.setattr(jobs_main, "ensure_indexes", fake_ensure_indexes)
    monkeypatch.setattr(jobs_main, "run_collect", fake_run_collect)
    monkeypatch.setattr(jobs_main, "close_client", fake_close_client)

    args = build_parser().parse_args(["collect", "--watch", "vn-test"])
    code = await _dispatch(args)
    assert code == expected_exit
    assert closed is True

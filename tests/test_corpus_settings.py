from app.config.settings import Settings


def test_collection_settings_defaults():
    s = Settings(_env_file=None)
    assert s.author_hash_salt is None
    assert s.max_tos_risk == "medium"
    assert s.max_items_per_connector_run == 500
    assert s.web_max_pages_per_watch == 10
    assert s.collect_cron == "0 7 * * *"
    assert s.analyze_cron == "0 6 * * 0"
    assert s.web_search_provider_list() == ["tavily", "firecrawl", "serper", "serpapi"]
    assert s.rss_feed_list() == []


def test_collection_settings_env_override(monkeypatch):
    monkeypatch.setenv("AUTHOR_HASH_SALT", "secret-salt")
    monkeypatch.setenv("MAX_TOS_RISK", "low")
    monkeypatch.setenv("WEB_SEARCH_PROVIDERS", "serper, tavily")
    monkeypatch.setenv("RSS_FEEDS", "https://a.com/rss, https://b.com/atom")
    monkeypatch.setenv("YOUTUBE_API_KEY", "yt-key")
    s = Settings(_env_file=None)
    assert s.author_hash_salt == "secret-salt"
    assert s.max_tos_risk == "low"
    assert s.youtube_api_key == "yt-key"
    assert s.web_search_provider_list() == ["serper", "tavily"]
    assert s.rss_feed_list() == ["https://a.com/rss", "https://b.com/atom"]

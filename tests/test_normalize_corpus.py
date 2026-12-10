import pytest

from collection.normalize import (
    ConfigurationError,
    compute_author_hash,
    compute_content_hash,
    normalize_draft,
    scrub_pii,
)
from connectors.base import ItemDraft


def test_scrub_pii_removes_emails_phones_and_mentions():
    raw = (
        "Contact @john_doe at john.doe+test@example.com or call +84 912-345-678 "
        "or 0987654321 or (415) 555-0199 for help."
    )
    cleaned = scrub_pii(raw)
    assert "john.doe" not in cleaned
    assert "@john_doe" not in cleaned
    assert "912" not in cleaned
    assert "0987654321" not in cleaned
    assert "555-0199" not in cleaned
    assert "Contact" in cleaned


def test_author_hash_is_deterministic_and_platform_scoped():
    h1 = compute_author_hash("youtube", "alice", "my-salt")
    h2 = compute_author_hash("youtube", "alice", "my-salt")
    h3 = compute_author_hash("hackernews", "alice", "my-salt")
    assert h1 == h2
    assert h1 != h3
    assert compute_author_hash("youtube", None, "my-salt") is None
    assert compute_author_hash("youtube", "   ", "my-salt") is None


def test_missing_salt_raises_configuration_error():
    draft = ItemDraft(
        platform="hackernews",
        platform_item_id="1",
        kind="comment",
        url="https://news.ycombinator.com/item?id=1",
        text="hello",
        author_raw="bob",
    )
    with pytest.raises(ConfigurationError):
        normalize_draft(draft, watch_id="w1", market="us", query_lang="en", salt=None)
    with pytest.raises(ConfigurationError):
        normalize_draft(draft, watch_id="w1", market="us", query_lang="en", salt="   ")


def test_content_hash_ignores_urls_and_whitespace_to_catch_crossposts():
    t1 = "App crashes when exporting CSV!   See https://example.com/a?x=1"
    t2 = "app crashes when exporting csv! see https://other.org/b"
    assert compute_content_hash(t1) == compute_content_hash(t2)


def test_normalize_draft_populates_fields_and_falls_back_to_query_lang():
    draft = ItemDraft(
        platform="app_store",
        platform_item_id="r-99",
        kind="review",
        parent_id="app-1",
        url="https://apps.apple.com/us/app/id1",
        title="Buggy sync",
        text="Email me at a@b.com @devteam",
        author_raw="user42",
        engagement={"rating": 1},
    )
    item = normalize_draft(
        draft, watch_id="w1", market="vn", query_lang="vi", salt="salt-1"
    )
    assert item.lang == "vi"
    assert item.market == "vn"
    assert item.watch_ids == ["w1"]
    assert "a@b.com" not in item.text
    assert "@devteam" not in item.text
    assert item.author_hash == compute_author_hash("app_store", "user42", "salt-1")

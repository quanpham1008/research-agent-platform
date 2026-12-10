"""PII scrubbing, HMAC author hashing, URL-free content hashing, and ItemDraft normalization."""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import re

from connectors.base import ItemDraft
from persistence.models.corpus import ItemDoc, Market
from persistence.models.documents import utcnow


class ConfigurationError(RuntimeError):
    """Raised when required runtime configuration (such as AUTHOR_HASH_SALT) is missing."""


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_MENTION_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_.-]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?|\d{2,4}[\s.-]?)\d{3,4}[\s.-]?\d{3,4}(?!\w)"
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")


def require_salt(salt: str | None) -> str:
    """Validate and return the stripped HMAC salt, raising ConfigurationError if missing."""
    if not salt or not salt.strip():
        raise ConfigurationError(
            "AUTHOR_HASH_SALT must be configured before running collection"
        )
    return salt.strip()


def scrub_pii(text: str) -> str:
    """Replace emails, @mentions, and phone numbers in text with redacted placeholders."""
    if not text:
        return ""
    cleaned = _EMAIL_RE.sub("[email]", text)
    cleaned = _MENTION_RE.sub("[mention]", cleaned)
    cleaned = _PHONE_RE.sub("[phone]", cleaned)
    return cleaned


def compute_author_hash(
    platform: str, author_raw: str | None, salt: str | None
) -> str | None:
    """Compute a platform-scoped HMAC-SHA256 hex digest for a non-empty author identifier."""
    secret = require_salt(salt)
    if not author_raw or not author_raw.strip():
        return None
    msg = f"{platform}:{author_raw.strip()}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def compute_content_hash(text: str) -> str:
    """Stable SHA-256 hash of lowercased, whitespace-collapsed, URL-stripped text."""
    stripped = _URL_RE.sub(" ", text or "")
    normalized = _WS_RE.sub(" ", stripped.lower()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_draft(
    draft: ItemDraft,
    *,
    watch_id: str,
    market: Market,
    query_lang: str,
    salt: str | None,
    now: datetime | None = None,
) -> ItemDoc:
    """Scrub PII, hash author and content, and convert an ItemDraft into an ItemDoc."""
    require_salt(salt)
    ts = now or utcnow()
    clean_title = scrub_pii(draft.title)
    clean_text = scrub_pii(draft.text)
    hash_input = f"{clean_title} {clean_text}".strip() if not clean_text else clean_text
    return ItemDoc(
        platform=draft.platform,
        platform_item_id=draft.platform_item_id,
        kind=draft.kind,
        parent_id=draft.parent_id,
        url=draft.url,
        title=clean_title,
        text=clean_text,
        lang=(draft.lang or query_lang).lower(),
        market=market,
        author_hash=compute_author_hash(draft.platform, draft.author_raw, salt),
        published_at=draft.published_at,
        collected_at=ts,
        updated_at=ts,
        engagement=dict(draft.engagement),
        watch_ids=[watch_id],
        content_hash=compute_content_hash(hash_input),
        meta=dict(draft.meta),
    )

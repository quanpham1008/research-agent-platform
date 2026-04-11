from core.normalization import content_hash, normalize_text


def test_normalize():
    assert "  " not in normalize_text("Hello   World")


def test_content_hash_stable():
    assert content_hash("a", "u1") == content_hash("a", "u1")
    assert content_hash("a", "u1") != content_hash("b", "u1")

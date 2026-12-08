"""
Tag rules shared by the app routes and the /v1 API.
"""
MAX_TAGS = 20
MAX_TAG_LENGTH = 30


def normalize_tags(tags) -> list:
    """Trim, collapse spaces, lower-case, drop blanks and duplicates, cap the count."""
    seen, out = set(), []
    for raw in tags:
        tag = " ".join(str(raw).split())[:MAX_TAG_LENGTH].lower()
        if tag and tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out[:MAX_TAGS]

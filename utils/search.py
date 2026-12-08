"""
Word-by-word search that ignores case and accents.

Done in Python so SQLite and PostgreSQL behave the same without any extension; a user's
own transcripts are few enough for that.
"""
import re
import unicodedata
from typing import Optional

MAX_TERMS = 10
SNIPPET = 200  # characters of context around a hit

_MARKS = re.compile("[\\u0300-\\u036f]")


def fold(text: str) -> str:
    """Lower case, no accents or ligatures, straight apostrophes"""
    text = _MARKS.sub("", unicodedata.normalize("NFKD", text or ""))
    return text.casefold().replace("œ", "oe").replace("æ", "ae").replace("’", "'")


def parse_terms(query: str) -> list:
    """Words, or "quoted phrases", folded"""
    found = re.findall(r'"([^"]+)"|([^\s"]+)', query or "")
    terms = [" ".join(fold(phrase or word).split()) for phrase, word in found]
    return [t for t in dict.fromkeys(terms) if t][:MAX_TERMS]


def matches(terms: list, *fields: str) -> bool:
    """Every term appears somewhere in the fields (not necessarily the same one)"""
    haystack = "\n".join(" ".join(fold(f).split()) for f in fields if f)
    return all(t in haystack for t in terms)


def snippet(text: str, terms: list) -> Optional[str]:
    """The text around the most telling term (the longest) found in it"""
    flat = " ".join((text or "").split())
    folded = fold(flat)
    for term in sorted(terms, key=len, reverse=True):
        hit = folded.find(term)
        if hit < 0:
            continue
        # Folding changes lengths (accents, ligatures): find the same spot in the original.
        position = length = 0
        while position < len(flat) and length < hit:
            length += len(fold(flat[position]))
            position += 1
        start = max(0, position - SNIPPET // 2)
        end = min(len(flat), position + len(term) + SNIPPET // 2)
        return ("…" if start else "") + flat[start:end] + ("…" if end < len(flat) else "")
    return None

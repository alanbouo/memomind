"""Words the transcription probably got wrong: checking the AI's proposals and applying them.

Replacements match whole words only ("Art" never touches "Arthur"), ignore case,
and never touch the "A:" speaker labels at the start of a line.
"""
import re
from typing import Iterable, List, Optional

MAX_SUGGESTIONS = 5
MAX_LENGTH = 60
MAX_WORDS = 4  # beyond that it is a rewritten sentence, not a misheard word
CONTEXT_CHARS = 60

_LABEL = re.compile(r"^([A-Z]\d{0,2}: )?(.*)$", re.S)


def _pattern(term: str) -> re.Pattern:
    body = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _bodies(text: str):
    """(label, spoken text) for each line."""
    for line in (text or "").split("\n"):
        label, body = _LABEL.match(line).groups()
        yield label or "", body


def count(text: str, term: str) -> int:
    pattern = _pattern(term)
    return sum(len(pattern.findall(body)) for _, body in _bodies(text))


def replace_in_text(text: str, term: str, replacement: str) -> str:
    pattern = _pattern(term)
    return "\n".join(label + pattern.sub(lambda _: replacement, body) for label, body in _bodies(text))


def _replace_in_words(words: list, term: str, replacement: str) -> list:
    """Word timings must follow: long passages are rebuilt from them for display."""
    pattern = _pattern(term)
    joined, spans = "", []
    for word in words:
        if joined:
            joined += " "
        start = len(joined)
        joined += str(word.get("text") or "")
        spans.append((start, len(joined)))
    out, next_word = [], 0
    matches = list(pattern.finditer(joined))
    m = 0
    while next_word < len(words):
        start, end = spans[next_word]
        if m >= len(matches) or matches[m].start() >= end:
            out.append(words[next_word])
            next_word += 1
            continue
        # Merge every word touched by this match (and by any other starting inside them).
        last, text, cursor = next_word, "", start
        while m < len(matches) and matches[m].start() < spans[last][1]:
            while spans[last][1] < matches[m].end():
                last += 1
            text += joined[cursor:matches[m].start()] + replacement
            cursor = matches[m].end()
            m += 1
        text += joined[cursor:spans[last][1]]
        out.append({**words[next_word], "text": text, "end": words[last].get("end")})
        next_word = last + 1
    return out


def replace_in_json(data: dict, term: str, replacement: str) -> dict:
    pattern = _pattern(term)
    sub = lambda value: pattern.sub(lambda _: replacement, value)
    if isinstance(data.get("text"), str):
        data["text"] = sub(data["text"])
    for utterance in data.get("utterances") or []:
        if isinstance(utterance.get("text"), str):
            utterance["text"] = sub(utterance["text"])
        if utterance.get("words"):
            utterance["words"] = _replace_in_words(utterance["words"], term, replacement)
    if data.get("words"):
        data["words"] = _replace_in_words(data["words"], term, replacement)
    return data


def clean_term(term) -> str:
    return " ".join(str(term or "").split()).strip(" .,;:!?«»\"")[:MAX_LENGTH]


def worth_remembering(term: str) -> bool:
    """Names and technical terms make good hints; ordinary words only disturb the transcription."""
    return any(c.isupper() or c.isdigit() for c in term) or "." in term.strip(".")


def _narrow(heard: str, suggestion: str):
    """Drop the words both sides share at either end: "Core Team VUJS" → "VUJS"."""
    a, b = heard.split(), suggestion.split()
    while len(a) > 1 and len(b) > 1 and a[0].lower() == b[0].lower():
        a, b = a[1:], b[1:]
    while len(a) > 1 and len(b) > 1 and a[-1].lower() == b[-1].lower():
        a, b = a[:-1], b[:-1]
    return " ".join(a), " ".join(b)


def validate(proposals: Iterable, text: str, vocabulary: Iterable[str] = ()) -> List[dict]:
    """Keep the proposals that are actually in the text and change something."""
    known = {v.lower() for v in vocabulary}
    out, seen = [], set()
    for p in proposals or []:
        if not isinstance(p, dict):
            continue
        heard, suggestion = _narrow(clean_term(p.get("heard")), clean_term(p.get("suggestion")))
        if len(heard.split()) > MAX_WORDS:
            continue
        key = heard.lower()
        if len(heard) < 2 or not suggestion or key == suggestion.lower() or key in seen or key in known:
            continue
        if not count(text, heard):
            continue
        seen.add(key)
        out.append({"heard": heard, "suggestion": suggestion})
    return out[:MAX_SUGGESTIONS]


def present(text: str, suggestion: dict) -> Optional[dict]:
    """The suggestion with how many times it occurs and the first passage, or None if it is gone."""
    pattern = _pattern(suggestion["heard"])
    total = count(text, suggestion["heard"])
    if not total:
        return None
    for _, body in _bodies(text):
        match = pattern.search(body)
        if match:
            before, after = body[:match.start()], body[match.end():]
            return {
                **suggestion,
                "count": total,
                "before": ("…" if len(before) > CONTEXT_CHARS else "") + before[-CONTEXT_CHARS:],
                "match": match.group(0),
                "after": after[:CONTEXT_CHARS] + ("…" if len(after) > CONTEXT_CHARS else ""),
            }
    return None

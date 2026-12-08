"""
API for a user's own data, meant for scripts and AI agents.

Authenticate with a personal API key (`Authorization: Bearer mm_...`), created from
the app with a normal sign-in. A key reads; with the "organize" right it can also
rename, tag, name speakers, edit the summary, pin and archive. No key can delete,
create keys or reach the account. A normal access token is accepted on /v1 too.
"""
import hashlib
import json
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, defer, selectinload

from api.auth import decode_token
from api.database import ApiKey, SpeakerMapping, Transcript, TranscriptChange, TranscriptTag, User, get_db
from utils.search import matches, parse_terms, snippet
from utils.tags import normalize_tags
from utils.transcript_format import render_transcript_text, segment_utterances

KEY_PREFIX = "mm_"
MAX_KEYS_PER_USER = 10
RATE_LIMIT = 60  # requests per key per minute
MAX_PAGE = 100
MAX_TITLE = 200
MAX_SUMMARY = 4000
MAX_SPEAKER_NAME = 60

bearer = OAuth2PasswordBearer(tokenUrl="/auth/email/verify")
router = APIRouter()


def hash_key(key: str) -> str:
    # The key is 256 random bits, so a plain hash is enough (no need to slow it down).
    return hashlib.sha256(key.encode()).hexdigest()


def new_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


_hits: dict = defaultdict(deque)
_hits_lock = threading.Lock()


def _rate_limit(identity: str) -> None:
    now = time.monotonic()
    with _hits_lock:
        q = _hits[identity]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            raise HTTPException(status_code=429, detail="Too many requests, retry in a minute")
        q.append(now)


def current_user_from_jwt(token: str = Depends(bearer), db: Session = Depends(get_db)) -> User:
    """Sign-in required (used to manage keys: a key cannot create or revoke keys)"""
    if token.startswith(KEY_PREFIX):
        raise HTTPException(status_code=403, detail="This needs a signed-in session, not an API key")
    try:
        email = decode_token(token).get("sub")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.email == email).first() if email else None
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user


def _accept_key(token: str, db: Session) -> ApiKey:
    key = db.query(ApiKey).filter(ApiKey.key_hash == hash_key(token), ApiKey.revoked == 0).first()
    if not key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    _rate_limit(f"key:{key.id}")
    now = datetime.utcnow()
    if not key.last_used_at or (now - key.last_used_at).total_seconds() > 60:
        key.last_used_at = now
        db.commit()
    return key


def current_user_for_read(token: str = Depends(bearer), db: Session = Depends(get_db)) -> User:
    """API key or access token"""
    if not token.startswith(KEY_PREFIX):
        return current_user_from_jwt(token, db)
    return db.query(User).filter(User.id == _accept_key(token, db).user_id).one()


def current_organizer(token: str = Depends(bearer), db: Session = Depends(get_db)):
    """(user, source of the change): a key with the organize right, or an access token"""
    if not token.startswith(KEY_PREFIX):
        return current_user_from_jwt(token, db), "session"
    key = _accept_key(token, db)
    if not key.can_organize:
        raise HTTPException(status_code=403, detail="This API key is read-only")
    return db.query(User).filter(User.id == key.user_id).one(), key.name


# ============== Key management (signed-in session only) ==============

class KeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    organize: bool = False


def _key_json(k: ApiKey) -> dict:
    return {
        "id": k.id,
        "name": k.name,
        "prefix": k.prefix,
        "organize": bool(k.can_organize),
        "created_at": k.created_at.isoformat(),
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
    }


@router.post("/api-keys")
def create_api_key(body: KeyCreate, user: User = Depends(current_user_from_jwt), db: Session = Depends(get_db)):
    """Create a key, read-only unless `organize`. The key is shown once: only its hash is kept."""
    active = db.query(ApiKey).filter(ApiKey.user_id == user.id, ApiKey.revoked == 0).count()
    if active >= MAX_KEYS_PER_USER:
        raise HTTPException(status_code=400, detail=f"At most {MAX_KEYS_PER_USER} active keys, revoke one first")
    key = new_key()
    row = ApiKey(user_id=user.id, name=body.name.strip(), prefix=key[:8], key_hash=hash_key(key),
                 can_organize=int(body.organize))
    db.add(row)
    db.commit()
    db.refresh(row)
    return {**_key_json(row), "key": key}


@router.get("/api-keys")
def list_api_keys(user: User = Depends(current_user_from_jwt), db: Session = Depends(get_db)):
    rows = db.query(ApiKey).filter(ApiKey.user_id == user.id, ApiKey.revoked == 0).order_by(ApiKey.created_at.desc()).all()
    return [_key_json(k) for k in rows]


@router.delete("/api-keys/{key_id}")
def revoke_api_key(key_id: int, user: User = Depends(current_user_from_jwt), db: Session = Depends(get_db)):
    row = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Key not found")
    row.revoked = 1
    db.commit()
    return {"message": "Key revoked"}


# ============== Data ==============

@router.get("/v1/transcripts")
def list_transcripts(
    q: Optional[str] = Query(None, max_length=200, description='Words that must all appear, in any order; "quotes" for a phrase. Case and accents are ignored.'),
    tag: Optional[str] = None,
    since: Optional[datetime] = Query(None, description="Only transcripts created after this date (ISO 8601)"),
    until: Optional[datetime] = Query(None, description="Only transcripts created before this date (ISO 8601)"),
    include_archived: bool = False,
    limit: int = Query(20, ge=1, le=MAX_PAGE),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user_for_read),
    db: Session = Depends(get_db),
):
    """List or search transcripts, newest first. Text is not included: read one with /v1/transcripts/{id}."""
    query = db.query(Transcript).filter(Transcript.user_id == user.id, Transcript.status == "completed")
    if not include_archived:
        query = query.filter(Transcript.archived == 0)
    if tag:
        query = query.filter(Transcript.tags.any(TranscriptTag.tag == tag.strip().lower()))
    if since:
        query = query.filter(Transcript.created_at >= since)
    if until:
        query = query.filter(Transcript.created_at <= until)
    # The word-level JSON is by far the biggest column and nothing here reads it.
    light = defer(Transcript.json_content)
    query = query.options(light).order_by(Transcript.created_at.desc(), Transcript.id.desc())
    terms = parse_terms(q)
    if terms:
        # Matching needs the text in Python; read it in batches and keep only the ids.
        found = [
            t.id
            for t in query.options(selectinload(Transcript.tags), selectinload(Transcript.speaker_mappings)).yield_per(50)
            if matches(terms, t.filename, t.summary, t.text_content,
                       " ".join(x.tag for x in t.tags), " ".join(m.display_name for m in t.speaker_mappings))
        ]
        total = len(found)
        page = found[offset:offset + limit]
        by_id = {t.id: t for t in db.query(Transcript).options(light).filter(Transcript.id.in_(page)).all()}
        rows = [by_id[i] for i in page]
    else:
        total = query.count()
        rows = query.offset(offset).limit(limit).all()
    items = []
    for t in rows:
        item = {
            "id": t.id,
            "title": t.filename,
            "created_at": t.created_at.isoformat(),
            "tags": [x.tag for x in t.tags],
            "summary": t.summary,
            "word_count": len((t.text_content or "").split()),
            "speakers": [m.display_name for m in t.speaker_mappings],
        }
        if terms:
            item["match"] = snippet(t.text_content, terms)
        items.append(item)
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def _owned(db: Session, user: User, transcript_id: int) -> Transcript:
    t = db.query(Transcript).filter(Transcript.id == transcript_id, Transcript.user_id == user.id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transcript not found")
    return t


def _speaker_labels(t: Transcript) -> list:
    """The original speaker labels ("A", "B"...), which is what a speaker is renamed by"""
    labels = {m.original_label for m in t.speaker_mappings}
    try:
        utterances = json.loads(t.json_content or "{}").get("utterances") or []
    except json.JSONDecodeError:
        utterances = []
    if utterances:
        labels.update(u["speaker"] for u in utterances if u.get("speaker"))
    else:
        labels.update(re.findall(r"^([A-Z]|Speaker [A-Z0-9]+):", t.text_content or "", flags=re.MULTILINE))
    return sorted(labels)


@router.get("/v1/transcripts/{transcript_id}")
def get_transcript(
    transcript_id: int,
    timestamps: bool = False,
    max_chars: Optional[int] = Query(None, ge=1, description="Truncate the text (the reply says so)"),
    user: User = Depends(current_user_for_read),
    db: Session = Depends(get_db),
):
    """One transcript with its text, speaker names applied. Timestamps as [MM:SS] when asked."""
    t = _owned(db, user, transcript_id)
    mappings = {m.original_label: m.display_name for m in t.speaker_mappings}
    text = None
    if timestamps and t.json_content:
        try:
            utterances = json.loads(t.json_content).get("utterances") or []
            if utterances:
                text = render_transcript_text(segment_utterances(utterances), mappings, include_timestamps=True)
        except json.JSONDecodeError:
            pass
    if text is None:
        text = t.text_content or ""
        for label, name in mappings.items():
            text = re.sub(r"^" + re.escape(label) + r":", lambda _m, n=name: n + ":", text, flags=re.MULTILINE)
    truncated = bool(max_chars and len(text) > max_chars)
    if truncated:
        text = text[:max_chars]
    return {
        "id": t.id,
        "title": t.filename,
        "created_at": t.created_at.isoformat(),
        "tags": [x.tag for x in t.tags],
        "summary": t.summary,
        "status": t.status,
        "pinned": bool(t.pinned),
        "archived": bool(t.archived),
        "speaker_labels": {label: mappings.get(label) for label in _speaker_labels(t)},
        "text": text,
        "truncated": truncated,
    }


class TranscriptPatch(BaseModel):
    """Only the fields given are changed. There is nothing here that destroys a recording."""
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(None, max_length=MAX_TITLE)
    summary: Optional[str] = Field(None, max_length=MAX_SUMMARY, description='"" removes the summary')
    tags: Optional[list[str]] = Field(None, description="Replaces all the tags")
    speakers: Optional[dict[str, str]] = Field(None, description='{original label: name}; "" restores the label')
    pinned: Optional[bool] = None
    archived: Optional[bool] = None


@router.patch("/v1/transcripts/{transcript_id}")
def organize_transcript(
    transcript_id: int,
    patch: TranscriptPatch,
    organizer=Depends(current_organizer),
    db: Session = Depends(get_db),
):
    """Rename, tag, name speakers, edit the summary, pin or archive. The previous values are kept."""
    user, source = organizer
    t = _owned(db, user, transcript_id)
    before = {}

    if patch.title is not None:
        title = patch.title.strip()
        if not title:
            raise HTTPException(status_code=422, detail="The title can't be empty")
        if title != t.filename:
            before["title"], t.filename = t.filename, title
    if patch.summary is not None:
        summary = patch.summary.strip() or None
        if summary != t.summary:
            before["summary"], t.summary = t.summary or "", summary
    if patch.tags is not None:
        tags = normalize_tags(patch.tags)
        current = [x.tag for x in t.tags]
        if set(tags) != set(current):
            before["tags"] = current
            # Keep the existing rows: re-inserting a kept tag would break (transcript, tag) uniqueness.
            kept = [x for x in t.tags if x.tag in tags]
            t.tags = kept + [TranscriptTag(tag=tag) for tag in tags if tag not in current]
    if patch.speakers:
        known = _speaker_labels(t)
        mappings = {m.original_label: m for m in t.speaker_mappings}
        for label, name in patch.speakers.items():
            if label not in known:
                raise HTTPException(status_code=422, detail=f"Unknown speaker label {label!r}, expected one of {known}")
            name = name.strip()
            if len(name) > MAX_SPEAKER_NAME:
                raise HTTPException(status_code=422, detail="Speaker name too long")
            mapping = mappings.get(label)
            old = mapping.display_name if mapping else ""
            if name == old:
                continue
            before.setdefault("speakers", {})[label] = old
            if not name:
                t.speaker_mappings.remove(mapping)
                db.delete(mapping)
            elif mapping:
                mapping.display_name = name
            else:
                t.speaker_mappings.append(SpeakerMapping(original_label=label, display_name=name))
    # An archived entry has no place at the top (same rule as in the app).
    pinned = patch.pinned
    if patch.archived is not None and patch.archived != bool(t.archived):
        before["archived"], t.archived = bool(t.archived), int(patch.archived)
    if t.archived:
        pinned = False
    if pinned is not None and pinned != bool(t.pinned):
        before["pinned"], t.pinned = bool(t.pinned), int(pinned)

    if before:
        db.add(TranscriptChange(transcript_id=t.id, source=source, before=json.dumps(before, ensure_ascii=False)))
        db.commit()
    return {"id": t.id, "changed": sorted(before), "before": before}


@router.get("/v1/transcripts/{transcript_id}/changes")
def list_changes(transcript_id: int, user: User = Depends(current_user_for_read), db: Session = Depends(get_db)):
    """Changes made through /v1, newest first. Send a `before` back with PATCH to undo."""
    t = _owned(db, user, transcript_id)
    rows = db.query(TranscriptChange).filter(TranscriptChange.transcript_id == t.id).order_by(TranscriptChange.id.desc()).limit(50).all()
    return [{"at": c.created_at.isoformat(), "source": c.source, "before": json.loads(c.before)} for c in rows]


@router.get("/v1/tags")
def list_tags(user: User = Depends(current_user_for_read), db: Session = Depends(get_db)):
    rows = (
        db.query(TranscriptTag.tag, func.count(TranscriptTag.id))
        .join(Transcript, Transcript.id == TranscriptTag.transcript_id)
        .filter(Transcript.user_id == user.id)
        .group_by(TranscriptTag.tag)
        .order_by(TranscriptTag.tag)
        .all()
    )
    return [{"tag": tag, "count": n} for tag, n in rows]

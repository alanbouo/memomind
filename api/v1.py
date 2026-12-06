"""
Read-only API for a user's own data, meant for scripts and AI agents.

Authenticate with a personal API key (`Authorization: Bearer mm_...`), created from
the app with a normal sign-in. Keys can only read: they cannot create keys, delete,
edit or reach the account. A normal access token is accepted on /v1 too.
"""
import hashlib
import json
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from api.auth import decode_token
from api.database import ApiKey, SpeakerMapping, Transcript, TranscriptTag, User, get_db
from utils.transcript_format import render_transcript_text, segment_utterances

KEY_PREFIX = "mm_"
MAX_KEYS_PER_USER = 10
RATE_LIMIT = 60  # requests per key per minute
MAX_PAGE = 100
SNIPPET = 200  # characters of context around a search hit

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


def current_user_for_read(token: str = Depends(bearer), db: Session = Depends(get_db)) -> User:
    """API key or access token"""
    if not token.startswith(KEY_PREFIX):
        return current_user_from_jwt(token, db)
    key = db.query(ApiKey).filter(ApiKey.key_hash == hash_key(token), ApiKey.revoked == 0).first()
    if not key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    _rate_limit(f"key:{key.id}")
    now = datetime.utcnow()
    if not key.last_used_at or (now - key.last_used_at).total_seconds() > 60:
        key.last_used_at = now
        db.commit()
    return db.query(User).filter(User.id == key.user_id).one()


# ============== Key management (signed-in session only) ==============

class KeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


def _key_json(k: ApiKey) -> dict:
    return {
        "id": k.id,
        "name": k.name,
        "prefix": k.prefix,
        "created_at": k.created_at.isoformat(),
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
    }


@router.post("/api-keys")
def create_api_key(body: KeyCreate, user: User = Depends(current_user_from_jwt), db: Session = Depends(get_db)):
    """Create a read-only key. The key is shown once: only its hash is kept."""
    active = db.query(ApiKey).filter(ApiKey.user_id == user.id, ApiKey.revoked == 0).count()
    if active >= MAX_KEYS_PER_USER:
        raise HTTPException(status_code=400, detail=f"At most {MAX_KEYS_PER_USER} active keys, revoke one first")
    key = new_key()
    row = ApiKey(user_id=user.id, name=body.name.strip(), prefix=key[:8], key_hash=hash_key(key))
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


# ============== Read-only data ==============

def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _snippet(text: str, q: str) -> Optional[str]:
    i = text.lower().find(q.lower())
    if i < 0:
        return None
    start = max(0, i - SNIPPET // 2)
    end = min(len(text), i + len(q) + SNIPPET // 2)
    return ("…" if start else "") + text[start:end].replace("\n", " ") + ("…" if end < len(text) else "")


@router.get("/v1/transcripts")
def list_transcripts(
    q: Optional[str] = Query(None, description="Text to look for in the title, summary and transcript"),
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
    if q and q.strip():
        like = f"%{_escape_like(q.strip().lower())}%"
        query = query.filter(or_(
            func.lower(Transcript.filename).like(like, escape="\\"),
            func.lower(func.coalesce(Transcript.summary, "")).like(like, escape="\\"),
            func.lower(Transcript.text_content).like(like, escape="\\"),
        ))
    total = query.count()
    rows = query.order_by(Transcript.created_at.desc()).offset(offset).limit(limit).all()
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
        if q and q.strip():
            item["match"] = _snippet(t.text_content or "", q.strip())
        items.append(item)
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.get("/v1/transcripts/{transcript_id}")
def get_transcript(
    transcript_id: int,
    timestamps: bool = False,
    max_chars: Optional[int] = Query(None, ge=1, description="Truncate the text (the reply says so)"),
    user: User = Depends(current_user_for_read),
    db: Session = Depends(get_db),
):
    """One transcript with its text, speaker names applied. Timestamps as [MM:SS] when asked."""
    t = db.query(Transcript).filter(Transcript.id == transcript_id, Transcript.user_id == user.id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transcript not found")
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
        import re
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
        "text": text,
        "truncated": truncated,
    }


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

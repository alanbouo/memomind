"""
Tests for personal API keys and the read-only /v1 routes (api/v1.py).

Run with: python scripts/test_api_keys.py
Uses a throwaway SQLite database in a temp directory.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
os.chdir(tempfile.mkdtemp())  # the dev database is created in the working directory
os.environ.pop("DATABASE_URL", None)
os.environ["JWT_SECRET"] = "test-secret-not-for-production"

from fastapi.testclient import TestClient

from api import v1
from api.app import app
from api.auth import create_access_token
from api.database import ApiKey, SessionLocal, SpeakerMapping, Transcript, TranscriptTag, User, init_db

init_db()
db = SessionLocal()


def make_user(email):
    u = User(email=email, hashed_password="!")
    db.add(u)
    db.commit()
    return u


def make_transcript(user, title, text, tag=None, archived=0):
    t = Transcript(transcript_id=f"{user.id}_{title}", user_id=user.id, filename=title,
                   text_content=text, archived=archived)
    db.add(t)
    db.commit()
    if tag:
        db.add(TranscriptTag(transcript_id=t.id, tag=tag))
        db.commit()
    return t


alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
t1 = make_transcript(alice, "Réunion budget", "A: on valide le budget 100%_ok\nB: d'accord", tag="travail")
t2 = make_transcript(alice, "Courses", "A: acheter du pain", tag="perso")
t3 = make_transcript(alice, "Ancien", "budget archivé", archived=1)
tb = make_transcript(bob, "Secret", "budget de bob")
db.add(SpeakerMapping(transcript_id=t1.id, original_label="A", display_name="Alice"))
db.commit()

client = TestClient(app)
jwt_headers = {"Authorization": f"Bearer {create_access_token(alice.email)}"}
bob_headers = {"Authorization": f"Bearer {create_access_token(bob.email)}"}


def make_key(headers=jwt_headers, name="agent"):
    db.query(ApiKey).filter(ApiKey.user_id == alice.id).update({"revoked": 1})  # stay under the limit
    db.commit()
    r = client.post("/api-keys", json={"name": name}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def auth(key):
    return {"Authorization": f"Bearer {key}"}


def test_key_is_shown_once_and_stored_hashed():
    k = make_key()
    assert k["key"].startswith("mm_") and k["prefix"] == k["key"][:8]
    assert "key" not in client.get("/api-keys", headers=jwt_headers).json()[0]
    row = db.query(ApiKey).filter(ApiKey.id == k["id"]).one()
    assert row.key_hash == v1.hash_key(k["key"]) and k["key"] not in row.key_hash


def test_key_reads_only_its_owner_data():
    key = make_key()["key"]
    r = client.get("/v1/transcripts", headers=auth(key)).json()
    assert {i["title"] for i in r["items"]} == {"Réunion budget", "Courses"}  # no archived, nothing of bob's
    assert client.get(f"/v1/transcripts/{tb.id}", headers=auth(key)).status_code == 404


def test_search_filters_and_snippet():
    key = make_key()["key"]
    r = client.get("/v1/transcripts", params={"q": "budget"}, headers=auth(key)).json()
    assert r["total"] == 1 and "budget" in r["items"][0]["match"]
    assert client.get("/v1/transcripts", params={"tag": "perso"}, headers=auth(key)).json()["total"] == 1
    assert client.get("/v1/transcripts", params={"q": "100%_ok"}, headers=auth(key)).json()["total"] == 1
    assert client.get("/v1/transcripts", params={"q": "%"}, headers=auth(key)).json()["total"] == 1  # literal, not a wildcard
    assert client.get("/v1/transcripts", params={"include_archived": True}, headers=auth(key)).json()["total"] == 3


def test_transcript_applies_speaker_names_and_truncates():
    key = make_key()["key"]
    r = client.get(f"/v1/transcripts/{t1.id}", headers=auth(key)).json()
    assert r["text"].startswith("Alice:") and "B: d'accord" in r["text"] and not r["truncated"]
    r = client.get(f"/v1/transcripts/{t1.id}", params={"max_chars": 5}, headers=auth(key)).json()
    assert len(r["text"]) == 5 and r["truncated"]


def test_tags():
    key = make_key()["key"]
    assert client.get("/v1/tags", headers=auth(key)).json() == [{"tag": "perso", "count": 1}, {"tag": "travail", "count": 1}]


def test_key_cannot_manage_keys_or_reach_the_rest_of_the_api():
    key = make_key()["key"]
    assert client.post("/api-keys", json={"name": "x"}, headers=auth(key)).status_code == 403
    assert client.get("/api-keys", headers=auth(key)).status_code == 403
    assert client.delete("/account", headers=auth(key)).status_code == 401
    assert client.get("/transcripts/list", headers=auth(key)).status_code == 401


def test_revoked_and_unknown_keys_are_refused():
    k = make_key()
    assert client.get("/v1/tags", headers=auth(k["key"])).status_code == 200
    assert client.delete(f"/api-keys/{k['id']}", headers=bob_headers).status_code == 404  # not bob's key
    assert client.delete(f"/api-keys/{k['id']}", headers=jwt_headers).status_code == 200
    assert client.get("/v1/tags", headers=auth(k["key"])).status_code == 401
    assert client.get("/v1/tags", headers=auth("mm_nope")).status_code == 401


def test_rate_limit():
    key = make_key()["key"]
    v1._hits.clear()
    codes = [client.get("/v1/tags", headers=auth(key)).status_code for _ in range(v1.RATE_LIMIT + 1)]
    assert codes[:-1] == [200] * v1.RATE_LIMIT and codes[-1] == 429
    v1._hits.clear()


def test_key_limit():
    db.query(ApiKey).filter(ApiKey.user_id == alice.id).update({"revoked": 1})
    db.commit()
    for i in range(v1.MAX_KEYS_PER_USER):
        assert client.post("/api-keys", json={"name": f"k{i}"}, headers=jwt_headers).status_code == 200
    assert client.post("/api-keys", json={"name": "one too many"}, headers=jwt_headers).status_code == 400


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except Exception as e:
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)

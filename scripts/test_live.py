"""
Tests for the live assistant routes (api/live.py).

Run with: python scripts/test_live.py
Transcription and model are replaced by stubs.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

os.chdir(tempfile.mkdtemp())
os.environ.pop("DATABASE_URL", None)
os.environ.setdefault("JWT_SECRET", "secret-de-test-" + "x" * 32)
os.environ["LIVE_ASSIST_USERS"] = "yes@example.com"

from fastapi.testclient import TestClient

from api import live, transcription
from api.app import app
from api.auth import create_access_token
from api.database import SessionLocal, Transcript, User

client = TestClient(app)

db = SessionLocal()
for email in ("yes@example.com", "no@example.com"):
    db.add(User(email=email, hashed_password="x"))
db.commit()
db.close()


def auth(email):
    return {"Authorization": f"Bearer {create_access_token(email)}"}


def send(email, audio=b"RIFF....", **data):
    return client.post("/live/transcribe", files={"file": ("s.wav", audio, "audio/wav")}, data=data, headers=auth(email))


def test_only_listed_accounts():
    assert send("no@example.com").status_code == 403
    assert client.post("/live/assist", json={"lines": []}, headers=auth("no@example.com")).status_code == 403
    assert client.get("/live", headers=auth("no@example.com")).json() == {"enabled": False}


def test_open_to_every_account_without_a_list():
    listed = os.environ.pop("LIVE_ASSIST_USERS")
    try:
        assert live.allowed("no@example.com")
    finally:
        os.environ["LIVE_ASSIST_USERS"] = listed


def test_segment_is_transcribed_and_noise_dropped():
    seen = {}
    def fake(path, language, vocabulary=()):
        seen.update(language=language, audio=Path(path).read_bytes(), path=path)
        return seen["says"]
    transcription.transcribe_segment = fake
    seen["says"] = " Et vous proposez quoi ? "
    assert send("yes@example.com", language="es").json() == {"text": "Et vous proposez quoi ?"}
    assert seen["language"] == "es" and not Path(seen["path"]).exists()  # audio deleted
    send("yes@example.com", language="")
    assert seen["language"] is None  # empty = detect
    assert live.clean_segment("Merci, on se rappelle lundi.") == "Merci, on se rappelle lundi."
    for noise in ("Sous-titres réalisés par la communauté d'Amara.org", " ... ", "¡Gracias!"):
        seen["says"] = noise
        assert send("yes@example.com").json() == {"text": ""}


def test_too_long_a_segment_is_refused():
    assert send("yes@example.com", audio=b"x" * (live.MAX_SEGMENT_BYTES + 1)).status_code == 413


def test_assist_passes_the_conversation_on():
    got = {}
    def fake(lines, context="", shown=(), ask=""):
        got.update(lines=lines, context=context, ask=ask)
        return {"type": "attente", "titre": "Il attend un prix", "phrase": "…"}
    live.assist = fake
    body = {"lines": [{"who": "Interlocuteur", "text": "Combien ?"}], "context": "appel client"}
    assert client.post("/live/assist", json=body, headers=auth("yes@example.com")).json()["type"] == "attente"
    assert got == {"lines": body["lines"], "context": "appel client", "ask": ""}


def test_a_conversation_can_be_kept_as_a_memo():
    lines = [("Moi", "Bonjour, merci d'avoir répondu.", 0), ("Interlocuteur", "Combien pour dix personnes ?", 4000)]
    body = {
        "filename": "Conversation du 13 décembre",
        "text": "\n".join(f"{who}: {text}" for who, text, _ in lines),
        "json_response": {"utterances": [
            {"speaker": who, "text": text, "start": at, "end": at + 2000} for who, text, at in lines]},
    }
    r = client.post("/transcripts/import", json=body, headers=auth("yes@example.com"))
    assert r.status_code == 200
    db = SessionLocal()
    row = db.query(Transcript).filter(Transcript.id == r.json()["database_id"]).one()
    assert row.status == "completed" and "Interlocuteur: Combien pour dix personnes ?" in row.text_content
    assert row.user.email == "yes@example.com"
    db.close()


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")

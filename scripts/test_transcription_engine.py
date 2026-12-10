"""
Tests for the choice of transcription engine (api/transcription.py) and stt_server/assemble.py.

Run with: python scripts/test_transcription_engine.py
Needs the project's requirements. Both engines are replaced by stubs, so nothing is sent.
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
sys.path.append(str(ROOT / "stt_server"))

os.chdir(tempfile.mkdtemp())
os.environ.pop("DATABASE_URL", None)
os.environ.setdefault("JWT_SECRET", "secret-de-test-" + "x" * 32)

import httpx
from fastapi.testclient import TestClient

from api import transcription
from api.app import app
from api.auth import create_access_token
from api.database import SessionLocal, User
from assemble import build_utterances

audio = Path("a.mp3")
audio.write_bytes(b"not really audio")
sent_to_assemblyai, sent_to_local = [], []

transcription.transcribe_audio = lambda path, key, language="fr": (
    sent_to_assemblyai.append(path) or SimpleNamespace(text="aai", utterances=[], json_response={})
)
clock = [0.0]  # a fake clock: waiting moves it forward instantly
transcription.time = SimpleNamespace(
    monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds)
)


def local_answers(*outcomes):
    """Each call to our server takes the next outcome: a status code, or an exception."""
    queue = list(outcomes)

    def post(url, **kwargs):
        sent_to_local.append(kwargs["data"])
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, Exception):
            raise outcome
        return httpx.Response(outcome, json={
            "text": "bonjour",
            "utterances": [{"speaker": "A", "text": "bonjour", "start": 0, "end": 500,
                            "words": [{"text": "bonjour", "start": 0, "end": 500}]}],
        })

    transcription.httpx.post = post


def setup(configured=True):
    sent_to_assemblyai.clear()
    sent_to_local.clear()
    for name, value in (("STT_LOCAL_URL", "http://stt.test"), ("STT_LOCAL_TOKEN", "t" * 32)):
        if configured:
            os.environ[name] = value
        else:
            os.environ.pop(name, None)


DOWN = httpx.ConnectError("refused")


def test_without_local_server_nothing_changes():
    setup(configured=False)
    assert transcription.transcribe(str(audio), "key").engine == "assemblyai"
    assert not sent_to_local


def test_local_server_is_used_with_the_vocabulary():
    setup()
    local_answers(200)
    job = transcription.transcribe(str(audio), "key", vocabulary=["Vue.js", "vue.js", " Demey "])
    assert job.engine == "local" and job.utterances[0].words[0].text == "bonjour"
    assert sent_to_local[0]["vocabulary"] == '["Vue.js", "Demey"]'
    assert not sent_to_assemblyai


def test_server_down_without_consent_never_reaches_assemblyai():
    for outcome in (DOWN, 503, 500, 401):
        setup()
        local_answers(outcome)
        try:
            transcription.transcribe(str(audio), "key", wait_seconds=300)
        except (transcription.TranscriptionUnavailable, RuntimeError):
            pass
        else:
            raise AssertionError("should have failed")
        assert not sent_to_assemblyai, outcome


def test_server_down_with_consent_falls_back():
    for outcome in (DOWN, 503, 500):
        setup()
        local_answers(outcome)
        assert transcription.transcribe(str(audio), "key", allow_fallback=True).engine == "assemblyai"


def test_waits_for_the_server_to_come_back():
    setup()
    local_answers(DOWN, DOWN, 200)
    assert transcription.transcribe(str(audio), "key", wait_seconds=600).engine == "local"
    assert len(sent_to_local) == 3 and not sent_to_assemblyai


def test_speakers_and_glued_words():
    words = [(0.0, 0.4, " Tu"), (0.4, 0.6, " m"), (0.6, 1.0, "'entends"), (2.0, 2.5, " Oui")]
    utterances = build_utterances(words, [(0.0, 1.1, "SPEAKER_01"), (1.9, 3.0, "SPEAKER_00")])
    assert [(u["speaker"], u["text"]) for u in utterances] == [("A", "Tu m'entends"), ("B", "Oui")]
    assert utterances[1]["start"] == 2000
    assert build_utterances([], []) == []
    assert build_utterances(words, [])[0]["speaker"] == "A"


def test_settings_keep_the_choice_and_the_vocabulary():
    setup()
    db = SessionLocal()
    db.add(User(email="a@example.com", hashed_password="x"))
    db.commit()
    db.close()
    client = TestClient(app)
    auth = {"Authorization": f"Bearer {create_access_token('a@example.com')}"}
    before = client.get("/settings", headers=auth).json()
    assert before["stt_fallback"] is False and before["local_transcription"] is True
    client.put("/settings", json={"stt_fallback": True, "vocabulary": ["Vue.js", ""]}, headers=auth).raise_for_status()
    after = client.get("/settings", headers=auth).json()
    assert after["stt_fallback"] is True and after["vocabulary"] == ["Vue.js"]


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")

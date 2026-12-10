"""
Tests for the voice assistant (api/talk.py).

Run with: python scripts/test_talk.py
The model is replaced by a stub that searches the memos, then answers.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

os.chdir(tempfile.mkdtemp())
os.environ.pop("DATABASE_URL", None)
os.environ.pop("LIVE_ASSIST_USERS", None)
os.environ.setdefault("JWT_SECRET", "secret-de-test-" + "x" * 32)

from fastapi.testclient import TestClient

from api import llm, talk
from api.app import app
from api.auth import create_access_token
from api.database import SessionLocal, Transcript, User

client = TestClient(app)

db = SessionLocal()
me, other = User(email="me@example.com", hashed_password="x"), User(email="other@example.com", hashed_password="x")
db.add_all([me, other])
db.commit()
mine = Transcript(transcript_id="a", user_id=me.id, filename="Point Sigma", status="completed", summary="Formation IA", text_content="A: Sigma veut une formation à l'IA.")
theirs = Transcript(transcript_id="b", user_id=other.id, filename="Secret Sigma", status="completed", text_content="A: Sigma confidentiel")
db.add_all([mine, theirs])
db.commit()
ME, MINE, THEIRS = me.id, mine.id, theirs.id
db.close()

calls = []


class FakeStream:
    def __init__(self, texts, final):
        self.text_stream, self.final = iter(texts), final

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.final


def fake_stream(**params):
    calls.append(json.loads(json.dumps(params["messages"], default=vars)))
    if len(calls) == 1:
        tool = NS(type="tool_use", name="search_memos", id="t1", input={"query": "sigma"})
        return FakeStream(["Je regarde."], NS(stop_reason="tool_use", content=[NS(type="text", text="Je regarde."), tool]))
    return FakeStream(["Sigma veut ", "une formation."], NS(stop_reason="end_turn", content=[]))


llm._client = lambda: NS(messages=NS(stream=fake_stream))


def test_searches_only_my_memos_then_answers():
    calls.clear()
    auth = {"Authorization": f"Bearer {create_access_token('me@example.com')}"}
    r = client.post("/live/talk", json={"messages": [{"role": "user", "content": "Que veut Sigma ?"}]}, headers=auth)
    events = [json.loads(line) for line in r.text.splitlines()]
    assert "".join(e.get("t", "") for e in events) == "Je regarde. Sigma veut une formation."
    assert {"tool": "search_memos"} in events and events[-1] == {"done": True}
    found = calls[1][-1]["content"][0]["content"]
    assert "Point Sigma" in found and "Secret" not in found


def test_cannot_read_someone_else_memo():
    db = SessionLocal()
    assert "erreur" in talk.read_memo(db, ME, THEIRS)
    assert "formation" in talk.read_memo(db, ME, MINE)["texte"]
    db.close()


def test_needs_a_question_and_a_sign_in():
    auth = {"Authorization": f"Bearer {create_access_token('me@example.com')}"}
    assert client.post("/live/talk", json={"messages": []}, headers=auth).status_code == 400
    assert client.post("/live/talk", json={"messages": []}).status_code == 401


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")

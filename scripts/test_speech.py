"""
Tests for the server voice (api/speech.py).

Run with: python scripts/test_speech.py
The voice server is replaced by a local stub.
"""
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

os.chdir(tempfile.mkdtemp())
for name in ("DATABASE_URL", "LIVE_ASSIST_USERS", "TTS_URL", "TTS_TOKEN"):
    os.environ.pop(name, None)
os.environ.setdefault("JWT_SECRET", "secret-de-test-" + "x" * 32)
os.environ.update(STT_LOCAL_URL="http://127.0.0.1:1", STT_LOCAL_TOKEN="t" * 40, ANTHROPIC_API_KEY="test")

from fastapi.testclient import TestClient

from api.app import app
from api.auth import create_access_token
from api.database import SessionLocal, User

client = TestClient(app)
db = SessionLocal()
db.add(User(email="me@example.com", hashed_password="x"))
db.commit()
db.close()
AUTH = {"Authorization": f"Bearer {create_access_token('me@example.com')}"}

received = []
status = [200]


class VoiceServer(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        received.append((self.headers["Authorization"], body["text"]))
        self.send_response(status[0])
        self.end_headers()
        if status[0] == 200:
            self.wfile.write(b"\x01\x00" * 4000)

    def log_message(self, *a):
        pass


server = HTTPServer(("127.0.0.1", 0), VoiceServer)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"


def speak(text="Bonjour.", headers=AUTH):
    return client.post("/live/speak", json={"text": text}, headers=headers)


def test_browser_voice_when_there_is_no_server_voice():
    os.environ.pop("TTS_URL", None)
    assert "voices" not in client.get("/live", headers=AUTH).json()
    assert speak().status_code == 503


def test_streams_the_audio_with_the_transcription_token():
    os.environ["TTS_URL"] = URL
    status[0] = 200
    assert client.get("/live", headers=AUTH).json()["voices"] == ["fr"]
    r = speak("  Bonjour.  ")
    assert r.status_code == 200 and r.content == b"\x01\x00" * 4000
    assert received[-1] == ("Bearer " + "t" * 40, "Bonjour.")


def test_says_so_when_the_voice_server_fails():
    os.environ["TTS_URL"] = URL
    status[0] = 503
    assert speak().status_code == 503
    os.environ["TTS_URL"] = "http://127.0.0.1:1"
    assert speak().status_code == 503


def test_needs_a_sentence_and_a_sign_in():
    assert speak("   ").status_code == 400
    assert speak(headers={}).status_code == 401


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")

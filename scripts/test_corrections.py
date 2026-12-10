"""
Tests for the words-to-check feature (utils/corrections.py and the /corrections routes).

Run with: python scripts/test_corrections.py
Needs the project's requirements. The model is replaced by a stub, so nothing is spent.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

os.chdir(tempfile.mkdtemp())
os.environ.pop("DATABASE_URL", None)
os.environ.setdefault("JWT_SECRET", "secret-de-test-" + "x" * 32)

from fastapi.testclient import TestClient

from api.app import app
from api.auth import create_access_token
from api.database import SessionLocal, Transcript, User
from utils import corrections

client = TestClient(app)


def word(text, start):
    return {"text": text, "start": start, "end": start + 100}


def test_whole_words_only_and_labels_untouched():
    text = "A: Art et Arthur, art.\nB: rien"
    assert corrections.replace_in_text(text, "art", "Arte") == "A: Arte et Arthur, Arte.\nB: rien"
    assert corrections.count("S27: s27 S27", "s27") == 2  # the label "S27:" is not counted


def test_phrase_over_several_words_keeps_timings():
    words = [word("des", 0), word("participants", 100), word("à", 200), word("classe,", 300), word("oui", 400)]
    data = {"text": "des participants à classe, oui", "utterances": [{"text": "des participants à classe, oui", "words": words}]}
    out = corrections.replace_in_json(data, "à classe", "Atlas")["utterances"][0]
    assert out["text"] == "des participants Atlas, oui"
    assert [w["text"] for w in out["words"]] == ["des", "participants", "Atlas,", "oui"]
    assert (out["words"][2]["start"], out["words"][2]["end"]) == (200, 400)


def test_adjacent_matches():
    out = corrections._replace_in_words([word("VVS", 0), word("VVS", 100)], "VVS", "Vue.js")
    assert [w["text"] for w in out] == ["Vue.js", "Vue.js"]


def test_only_useful_proposals_survive():
    text = "A: il faut du VVS et du flotteur et Camille"
    proposals = [
        {"heard": "VVS", "suggestion": "Vue.js"},
        {"heard": "VVS", "suggestion": "VS"},            # duplicate
        {"heard": "absent", "suggestion": "présent"},     # not in the text
        {"heard": "flotteur", "suggestion": "flotteur"},  # changes nothing
        {"heard": "Camille", "suggestion": "Camile"},     # the user confirmed it
        "garbage",
    ]
    assert corrections.validate(proposals, text, ["Camille"]) == [{"heard": "VVS", "suggestion": "Vue.js"}]


def test_proposals_are_narrowed_to_the_wrong_word():
    text = "A: la Core Team VUJS et du flotteur en travail donc toujours sur ce qui est là"
    proposals = [
        {"heard": "Core Team VUJS", "suggestion": "Core Team Vue.js"},
        {"heard": "flotteur en travail", "suggestion": "Flutter en travail"},
        {"heard": "en travail donc toujours sur ce qui", "suggestion": "flutter"},  # a whole sentence
    ]
    assert corrections.validate(proposals, text) == [
        {"heard": "VUJS", "suggestion": "Vue.js"},
        {"heard": "flotteur", "suggestion": "Flutter"},
    ]


def test_what_is_worth_remembering():
    assert corrections.worth_remembering("Vue.js") and corrections.worth_remembering("Atlas")
    assert not corrections.worth_remembering("cours")


def make(email):
    db = SessionLocal()
    user = User(email=email, hashed_password="x")
    db.add(user)
    db.commit()
    row = Transcript(
        transcript_id=email, user_id=user.id, filename="r", status="completed",
        text_content="A: il manque quelqu'un en VVS\nB: oui VVS et flotteur",
        json_content=json.dumps({"utterances": [
            {"speaker": "A", "text": "il manque quelqu'un en VVS", "start": 0, "end": 900},
        ]}),
        corrections=json.dumps([{"heard": "VVS", "suggestion": "Vue.js"}, {"heard": "flotteur", "suggestion": "Flutter"}]),
    )
    db.add(row)
    db.commit()
    pk = row.id
    db.close()
    return pk, {"Authorization": f"Bearer {create_access_token(email)}"}


def test_accept_then_undo():
    pk, auth = make("a@example.com")
    url = f"/transcripts/{pk}/corrections"
    first = client.get(url, headers=auth).json()["corrections"]
    assert first[0]["count"] == 2 and first[0]["match"] == "VVS"

    answer = client.post(url, json={"heard": "VVS", "replacement": "Vue.js"}, headers=auth).json()
    assert answer["replaced"] == 2 and answer["remembered"] == "Vue.js"
    assert [c["heard"] for c in answer["corrections"]] == ["flotteur"]
    utterances = client.get(f"/transcripts/{pk}/utterances", headers=auth).json()["utterances"]
    assert utterances[0]["text"] == "il manque quelqu'un en Vue.js"
    assert client.get("/settings", headers=auth).json()["vocabulary"] == ["Vue.js"]

    undone = client.post(url + "/undo", headers=auth).json()
    assert len(undone["corrections"]) == 2 and undone["can_undo"] is False
    assert client.get("/settings", headers=auth).json()["vocabulary"] == []


def test_confirming_a_word_changes_no_text():
    pk, auth = make("b@example.com")
    answer = client.post(f"/transcripts/{pk}/corrections", json={"heard": "VVS"}, headers=auth).json()
    assert answer["replaced"] == 0 and answer["remembered"] == "VVS"
    assert client.get(f"/transcripts/{pk}/utterances", headers=auth).json()["utterances"][0]["text"].endswith("VVS")


def test_someone_else_cannot_touch_it():
    pk, _ = make("c@example.com")
    _, other = make("d@example.com")
    assert client.get(f"/transcripts/{pk}/corrections", headers=other).status_code == 404
    assert client.post(f"/transcripts/{pk}/corrections", json={"heard": "VVS", "replacement": "x"}, headers=other).status_code == 404


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for test in tests:
        test()
        print("ok", test.__name__)
    print(f"{len(tests)} tests passed")

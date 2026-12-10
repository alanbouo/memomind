"""Self-hosted transcription: Whisper (words) + pyannote (who speaks), behind one HTTP route.

POST /transcribe  (multipart: file, language, vocabulary)  Authorization: Bearer $STT_TOKEN
returns the part of AssemblyAI's JSON that MemoMind uses: text and utterances
(speaker, text, start/end in milliseconds, words).

Audio is written to a temporary file for the length of the request, then deleted.
Nothing about its content is logged.
"""
import hmac
import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import torch
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from pyannote.audio import Pipeline

from assemble import build_utterances

TOKEN = os.environ.get("STT_TOKEN", "")
if len(TOKEN) < 32:
    raise SystemExit("STT_TOKEN must be set, at least 32 characters")
HF_TOKEN = os.environ.get("HF_TOKEN") or Path(os.environ.get("HF_TOKEN_FILE", "/run/hf_token")).read_text().strip()
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "large-v3-turbo")
MAX_BYTES = int(os.getenv("STT_MAX_BYTES", str(200 * 1024 * 1024)))

whisper = WhisperModel(WHISPER_MODEL, device="cuda", compute_type="int8_float16")
diarization = Pipeline.from_pretrained("pyannote/speaker-diarization-community-1", token=HF_TOKEN)
diarization.to(torch.device("cuda"))
gpu = threading.Lock()  # one recording at a time: the card is small and shared

app = FastAPI(title="MemoMind STT", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok", "busy": gpu.locked()}


@app.post("/transcribe")
def transcribe(
    file: UploadFile = File(...),
    language: str = Form(""),          # ISO code, empty = detect
    vocabulary: str = Form("[]"),      # JSON list of words the speaker is likely to use
    authorization: str = Header(""),
):
    if not hmac.compare_digest(authorization.encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(401, "Invalid token")
    if file.size and file.size > MAX_BYTES:
        raise HTTPException(413, "File too large")
    try:
        terms = [str(t).strip() for t in json.loads(vocabulary) if str(t).strip()]
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(400, "vocabulary must be a JSON list")

    with tempfile.NamedTemporaryFile(suffix=".audio") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp.flush()
        try:
            samples = decode_audio(tmp.name, sampling_rate=16000)
        except Exception:
            raise HTTPException(400, "Unreadable audio file")

    started = time.time()
    with gpu:
        try:
            segments, info = whisper.transcribe(
                samples, language=language or None, word_timestamps=True,
                # The silence filter dropped quiet speakers in our tests: leave it off.
                vad_filter=False, condition_on_previous_text=False,
                hotwords=", ".join(terms) or None,
            )
            words = [(w.start, w.end, w.word) for s in segments for w in s.words]
            turns = []
            if words:
                output = diarization({"waveform": torch.from_numpy(samples).unsqueeze(0), "sample_rate": 16000})
                turns = [(t.start, t.end, spk)
                         for t, _, spk in output.exclusive_speaker_diarization.itertracks(yield_label=True)]
        finally:
            torch.cuda.empty_cache()  # give memory back to the other users of the card

    utterances = build_utterances(words, turns)
    duration = len(samples) / 16000
    print(f"transcribed {duration:.0f}s of audio in {time.time() - started:.0f}s", flush=True)
    return {
        "engine": f"whisper-{WHISPER_MODEL}+pyannote",
        "language_code": info.language,
        "audio_duration": round(duration),
        "text": " ".join(u["text"] for u in utterances),
        "utterances": utterances,
    }

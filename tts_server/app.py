"""Self-hosted voice: Kyutai TTS, behind one HTTP route.

POST /speak  (JSON: {"text": "..."})  Authorization: Bearer $TTS_TOKEN
streams the speech as it is generated: 16-bit little-endian mono PCM, 24 kHz.

French (and English) only. Nothing about the text is logged.
"""
import hmac
import os
import queue
import threading
import time

import numpy as np
import torch
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from moshi.models.loaders import CheckpointInfo
from moshi.models.tts import DEFAULT_DSM_TTS_REPO, TTSModel
from pydantic import BaseModel, Field

TOKEN = os.environ.get("TTS_TOKEN", "")
if len(TOKEN) < 32:
    raise SystemExit("TTS_TOKEN must be set, at least 32 characters")
# A French voice from kyutai/tts-voices (CML-TTS recordings, CC BY 4.0).
VOICE = os.getenv("TTS_VOICE", "cml-tts/fr/5790_4893_000052-0001_enhanced.wav")

jobs: "queue.Queue[tuple[str, queue.Queue, threading.Event]]" = queue.Queue(maxsize=8)
ready = threading.Event()


class Abandoned(Exception):
    """Nobody is listening any more: stop generating."""


def generate(tts, voice, text, emit, abandoned):
    def on_frame(frame):
        if abandoned.is_set():
            raise Abandoned
        if (frame != -1).all():
            pcm = tts.mimi.decode(frame[:, 1:, :]).cpu().numpy()[0, 0]
            emit((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())

    with torch.no_grad(), tts.mimi.streaming(1):
        tts.generate([tts.prepare_script([text], padding_between=1)], [voice], on_frame=on_frame)


def worker():
    """Owns the model: one sentence at a time, always on the same thread."""
    tts = TTSModel.from_checkpoint_info(
        CheckpointInfo.from_hf_repo(DEFAULT_DSM_TTS_REPO), n_q=32, temp=0.6, device="cuda")
    voice = tts.make_condition_attributes([tts.get_voice_path(VOICE)], cfg_coef=2.0)
    # The first generation compiles the model: pay for it now, not on the first question.
    generate(tts, voice, "Bonjour, je suis prêt.", lambda _: None, threading.Event())
    ready.set()
    print("voice ready", flush=True)
    while True:
        text, out, abandoned = jobs.get()
        started = time.time()
        try:
            if not abandoned.is_set():
                generate(tts, voice, text, out.put, abandoned)
                print(f"spoke {len(text)} characters in {time.time() - started:.1f}s", flush=True)
        except Abandoned:
            pass
        except Exception as e:  # the next sentence must still be served
            print(f"generation failed: {type(e).__name__}", flush=True)
            out.put(e)
            if isinstance(e, torch.cuda.OutOfMemoryError):
                torch.cuda.empty_cache()
        finally:
            out.put(None)


def run_worker():
    try:
        worker()
    except BaseException as e:
        print(f"voice model stopped: {type(e).__name__}: {e}", flush=True)
        os._exit(1)  # let Docker restart the service


threading.Thread(target=run_worker, daemon=True).start()
app = FastAPI(title="MemoMind TTS", docs_url=None, redoc_url=None, openapi_url=None)


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.get("/health")
def health():
    return {"status": "ok" if ready.is_set() else "loading"}


@app.post("/speak")
def speak(body: Speech, authorization: str = Header("")):
    if not hmac.compare_digest(authorization.encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(401, "Invalid token")
    if not ready.is_set():
        raise HTTPException(503, "Loading")
    out, abandoned = queue.Queue(), threading.Event()
    try:
        jobs.put_nowait((body.text, out, abandoned))
    except queue.Full:
        raise HTTPException(503, "Busy")
    try:
        first = out.get(timeout=20)  # fail with a status code while we still can
    except queue.Empty:
        first = TimeoutError()
    if first is None or isinstance(first, Exception):
        abandoned.set()
        raise HTTPException(503, "No audio")

    def audio():
        chunk = first
        try:
            while isinstance(chunk, bytes):
                yield chunk
                chunk = out.get(timeout=30)
        finally:
            abandoned.set()

    return StreamingResponse(audio(), media_type="audio/pcm", headers={"X-Sample-Rate": "24000"})

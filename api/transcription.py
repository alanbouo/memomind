"""Which engine transcribes: our own server when configured, otherwise AssemblyAI.

STT_LOCAL_URL and STT_LOCAL_TOKEN switch to the self-hosted service (stt_server/).
Without them nothing changes: AssemblyAI, as before.

The rule that matters: once our server is configured, audio goes to AssemblyAI
only if the user asked for that fallback. Otherwise we wait for our server, then
give up.
"""
import json
import os
import time
from types import SimpleNamespace
from typing import Optional, Sequence

import httpx

from scripts.transcribe import transcribe_audio

LOCAL = "local"
ASSEMBLYAI = "assemblyai"

RETRY_SECONDS = 60
DEFAULT_MAX_WAIT_SECONDS = 45 * 60
# Must stay under the delay after which a "processing" entry is declared lost.
MAX_WAIT_CEILING = 50 * 60
REQUEST_TIMEOUT = httpx.Timeout(30 * 60, connect=10)

MAX_TERMS = 50
MAX_TERM_LENGTH = 40

UNAVAILABLE_MESSAGE = "Notre serveur de transcription est indisponible pour le moment. Réessayez plus tard."


class TranscriptionUnavailable(Exception):
    """Our server could not be reached, and the user did not allow another engine."""


class _LocalDown(Exception):
    pass


def local_configured() -> bool:
    return bool(os.getenv("STT_LOCAL_URL") and os.getenv("STT_LOCAL_TOKEN"))


def max_wait_seconds() -> int:
    try:
        value = int(os.getenv("STT_MAX_WAIT_SECONDS", DEFAULT_MAX_WAIT_SECONDS))
    except ValueError:
        value = DEFAULT_MAX_WAIT_SECONDS
    return min(max(value, 0), MAX_WAIT_CEILING)


def clean_vocabulary(terms) -> list:
    """Trimmed, without duplicates, and short: Whisper only takes a brief list of hints."""
    out, seen = [], set()
    for term in terms or []:
        term = " ".join(str(term).replace(",", " ").split())[:MAX_TERM_LENGTH]
        if term and term.lower() not in seen:
            seen.add(term.lower())
            out.append(term)
    return out[:MAX_TERMS]


def load_vocabulary(stored: Optional[str]) -> list:
    try:
        return clean_vocabulary(json.loads(stored or "[]"))
    except (json.JSONDecodeError, TypeError):
        return []


def _as_job(body: dict) -> SimpleNamespace:
    """The shape the rest of the app reads from an AssemblyAI job."""
    utterances = [
        SimpleNamespace(
            speaker=u["speaker"], text=u["text"], start=u["start"], end=u["end"],
            words=[SimpleNamespace(text=w["text"], start=w["start"], end=w["end"]) for w in u.get("words", [])],
        )
        for u in body.get("utterances", [])
    ]
    return SimpleNamespace(text=body.get("text", ""), utterances=utterances, json_response=body, engine=LOCAL)


def _transcribe_local(audio_path: str, language: Optional[str], vocabulary: Sequence[str]):
    url = os.environ["STT_LOCAL_URL"].rstrip("/")
    try:
        with open(audio_path, "rb") as audio:
            response = httpx.post(
                f"{url}/transcribe",
                headers={"Authorization": f"Bearer {os.environ['STT_LOCAL_TOKEN']}"},
                files={"file": ("audio.mp3", audio, "audio/mpeg")},
                data={"language": language or "", "vocabulary": json.dumps(list(vocabulary))},
                timeout=REQUEST_TIMEOUT,
            )
    except httpx.TransportError as e:
        raise _LocalDown(type(e).__name__) from e
    if response.status_code in (502, 503, 504):
        raise _LocalDown(f"HTTP {response.status_code}")
    if response.status_code != 200:
        raise RuntimeError(f"Transcription failed (local server, HTTP {response.status_code})")
    return _as_job(response.json())


def transcribe_segment(audio_path: str, language: Optional[str], vocabulary: Sequence[str] = ()) -> str:
    """Text of a few seconds of live audio. Local server only: there is no time for a fallback."""
    if not local_configured():
        raise TranscriptionUnavailable("Live transcription needs the local server")
    try:
        return _transcribe_local(audio_path, language, clean_vocabulary(vocabulary)).text
    except _LocalDown as e:
        raise TranscriptionUnavailable(str(e)) from e


def _transcribe_assemblyai(audio_path: str, api_key: str, language: Optional[str]):
    job = transcribe_audio(audio_path, api_key, language=language)
    job.engine = ASSEMBLYAI
    return job


def transcribe(audio_path: str, api_key: Optional[str], language: Optional[str] = "fr",
               vocabulary: Sequence[str] = (), allow_fallback: bool = False, wait_seconds: int = 0):
    """Returns a job with .text, .utterances, .json_response and .engine.

    `wait_seconds`: how long to keep retrying our server when it is down (only
    for background work; a request someone is waiting on should pass 0).
    """
    if not local_configured():
        return _transcribe_assemblyai(audio_path, api_key, language)

    can_fall_back = allow_fallback and bool(api_key)
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            return _transcribe_local(audio_path, language, clean_vocabulary(vocabulary))
        except _LocalDown as e:
            print(f"[STT] Local server unavailable: {e}", flush=True)
            if can_fall_back:
                break
            if time.monotonic() + RETRY_SECONDS > deadline:
                raise TranscriptionUnavailable(UNAVAILABLE_MESSAGE) from e
            time.sleep(RETRY_SECONDS)
        except Exception as e:
            if not can_fall_back:
                raise
            print(f"[STT] Local transcription failed: {e}", flush=True)
            break
    print("[STT] Falling back to AssemblyAI, as the user allowed", flush=True)
    return _transcribe_assemblyai(audio_path, api_key, language)

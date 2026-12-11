"""The assistant's voice, generated on our own server (see tts_server/). French only for now."""
import os
from typing import Iterator

import httpx

LANGUAGES = ["fr"]
MAX_CHARS = 600  # one sentence


class SpeechUnavailable(Exception):
    pass


def _token() -> str:
    return os.getenv("TTS_TOKEN") or os.getenv("STT_LOCAL_TOKEN", "")


def configured() -> bool:
    return bool(os.getenv("TTS_URL") and _token())


def stream(text: str) -> Iterator[bytes]:
    """Audio of the text as it is generated: 16-bit mono PCM, 24 kHz.

    Raises SpeechUnavailable before returning if the server cannot do it.
    """
    if not configured():
        raise SpeechUnavailable("not configured")
    client = httpx.Client(timeout=httpx.Timeout(25, connect=3))
    try:
        request = client.build_request(
            "POST", f"{os.environ['TTS_URL'].rstrip('/')}/speak",
            headers={"Authorization": f"Bearer {_token()}"}, json={"text": text[:MAX_CHARS]})
        response = client.send(request, stream=True)
    except httpx.HTTPError as e:
        client.close()
        raise SpeechUnavailable(type(e).__name__) from e
    if response.status_code != 200:
        client.close()
        raise SpeechUnavailable(f"HTTP {response.status_code}")

    def chunks():
        try:
            yield from response.iter_bytes()
        finally:
            response.close()
            client.close()

    return chunks()

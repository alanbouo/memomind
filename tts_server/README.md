# MemoMind TTS

The voice of the live assistant, on our own GPU: [Kyutai TTS](https://huggingface.co/kyutai/tts-1.6b-en_fr)
(CC BY 4.0), with a French voice from [kyutai/tts-voices](https://huggingface.co/kyutai/tts-voices)
(CML-TTS, CC BY 4.0). Uses about 4 GB of GPU memory.

## Install

    echo "TTS_TOKEN=$(openssl rand -hex 32)" > .env   # or reuse the transcription token
    echo "TTS_BIND=<private network address>" >> .env
    docker compose up -d --build

The first start downloads the model. `curl <address>:8791/health` says `ok` once it can speak.

## API side

Set `TTS_URL=http://<address>:8791`. `TTS_TOKEN` defaults to `STT_LOCAL_TOKEN`.
Without `TTS_URL`, or if this service is down, the web app uses the browser's voice.

Another voice: set `TTS_VOICE` to a path in kyutai/tts-voices and add it to `environment`.

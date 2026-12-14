# MemoMind

Voice-memo transcription with speaker detection, and an AI you can ask questions about what was said.

**Open source (AGPL-3.0), so you can check what happens to your audio.**
Web app: [memomind.space](https://memomind.space) · iOS app: [App Store](https://apps.apple.com/fr/app/memomind-m%C3%A9mos-vocaux-ia/id6825675614)

---

## What it does

- **Transcribes** recordings (any audio format `ffmpeg` can read) with speaker labels and timestamps.
- **Summarises** each memo: title, short summary, tags.
- **Chat** with a memo, or search across all of them.
- **Suggests corrections** for words that were probably misheard, using your own vocabulary list.
- **Live assistant** (`/live`): record a meeting while an assistant follows along; keep the conversation as a memo.
- **Export** to TXT, JSON or a ZIP of everything.
- **Integrations**: personal API keys, an [MCP server](mcp_server/server.py) so an AI agent can read your memos, and signed [webhooks](docs/WEBHOOKS.md) (n8n, Make, Zapier…).
- **Sign in** with Google, Apple, or an e-mailed 6-digit code. No passwords.

## Where your data goes

| Data | What happens |
|---|---|
| **Audio** | Transcribed, then deleted as soon as the transcript is ready (and purged at startup if a crash left a file behind). |
| **Transcription** | Done on our own server with Whisper large-v3-turbo and pyannote ([`stt_server/`](stt_server/), two short files). If no self-hosted server is configured, the audio goes to AssemblyAI instead. |
| **Text** | Stored in the database. Sent to Anthropic when you use summaries, chat or suggested corrections. Never the audio. |

The full, current version is the in-app [privacy page](https://memomind.space/privacy). To verify the audio claim, read `run_transcription` in [`api/app.py`](api/app.py) and [`stt_server/app.py`](stt_server/app.py): the second one logs only durations.

## Repository layout

```
api/            FastAPI backend (auth, transcripts, chat, live assistant, webhooks)
frontend/       React + Vite + Tailwind web app
mobile/         Expo / React Native app (iOS, Android)
stt_server/     Self-hosted transcription service (Whisper + pyannote, NVIDIA GPU)
mcp_server/     MCP server giving an AI agent read access to your memos
scripts/        Transcription core, command-line tool, migrations, tests
docs/           Deployment, authentication, API keys, webhooks, AI chat
```

## Run it yourself

You need Python 3.9+, Node.js, `ffmpeg`, and an API key for each service you turn on:
[AssemblyAI](https://www.assemblyai.com/) (transcription, unless you host `stt_server`)
and [Anthropic](https://console.anthropic.com/) (summaries and chat).

```bash
git clone https://github.com/alanbouo/memomind.git
cd memomind
cp .env.example .env     # fill in AAI_API_KEY, ANTHROPIC_API_KEY and JWT_SECRET

# Backend, on http://localhost:8000
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.app:app --reload

# Web app, on http://localhost:3000
cd frontend && cp .env.example .env && npm install && npm run dev
```

`JWT_SECRET` has no default and the API refuses to start without it:
generate one with `openssl rand -hex 32`. Without a `RESEND_API_KEY`, the sign-in code is printed in the API log.

Or with Docker: `docker compose up`. A step-by-step version is in [docs/QUICK_START.md](docs/QUICK_START.md); production setups are in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/COOLIFY_DEPLOYMENT.md](docs/COOLIFY_DEPLOYMENT.md).

To host the transcription yourself, see [stt_server/README.md](stt_server/README.md).

### Command line

```bash
python scripts/main.py my_memo.m4a [high|medium|low]
```

### Tests

Each file in `scripts/` named `test_*.py` runs on its own, with the model and transcription stubbed:

```bash
python scripts/test_live.py
```

## Documentation

- [Authentication](docs/AUTHENTICATION.md)
- [API keys](docs/API_KEYS.md) (French)
- [Webhooks](docs/WEBHOOKS.md)
- [AI chat](docs/AI_CHAT_FEATURE.md)
- [Deployment](docs/DEPLOYMENT.md), [Coolify](docs/COOLIFY_DEPLOYMENT.md)
- [Changelog](CHANGELOG.md)

## Contributing and security

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
To report a vulnerability, read [SECURITY.md](SECURITY.md) first.

## License

[GNU Affero General Public License v3.0](LICENSE). You can read it, run your own copy and change it;
if you offer a modified version as a service, you must publish your changes under the same license.

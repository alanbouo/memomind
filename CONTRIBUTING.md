# Contributing

Issues and pull requests are welcome.

## Before you start

- For anything larger than a fix, open an issue first so we can agree on the direction.
- The code is licensed under the [AGPL-3.0](LICENSE). By contributing you agree that your contribution is released under it.

## Set up

Follow "Run it yourself" in the [README](README.md). You need your own API keys for the services you use; never commit a `.env` file.

## Checks

- Backend tests: each `scripts/test_*.py` runs on its own (`python scripts/test_live.py`), with the model and transcription stubbed. Run the ones that touch what you changed, and add a test when you fix a bug.
- Web app: `cd frontend && npm run build` must pass.
- Mobile app: `cd mobile && npm run typecheck` when you touch it.

## Pull requests

- One topic per pull request, with a description of what changes for the user.
- Do not add a service that receives audio or transcripts without saying so in the privacy page (`frontend/src/components/Legal.jsx`): the project's promise is that it is clear where the data goes.

# Transcription auto-hébergée

Whisper large-v3-turbo (texte) et pyannote community-1 (voix), sur une machine avec GPU NVIDIA.
Testé sur une RTX 3070 (8 Go) : environ 27 fois plus vite que le temps réel.

## Installer

1. Accepter les conditions de `pyannote/speaker-diarization-community-1` sur huggingface.co.
2. Dans ce dossier, sur la machine GPU : mettre le jeton Hugging Face (lecture) dans `hf_token`,
   et un secret dans `.env` : `STT_TOKEN=$(openssl rand -hex 32)`.
3. `docker compose up -d --build`
4. `curl http://127.0.0.1:8790/health`

Par défaut le service n'écoute que sur la machine elle-même. Pour que l'API le joigne, passer par un
réseau privé (Tailscale, WireGuard) et mettre son adresse dans `STT_BIND`. La requête reste ouverte
pendant toute la transcription (plusieurs minutes) : un proxy qui coupe à 100 s ne convient pas.

## Brancher MemoMind

Variables de l'API :

- `STT_LOCAL_URL` : par exemple `http://100.x.y.z:8790`
- `STT_LOCAL_TOKEN` : la valeur de `STT_TOKEN`
- `STT_MAX_WAIT_SECONDS` : attente maximale quand le service ne répond pas (2700 par défaut, 3000 au plus)

Sans ces deux premières variables, l'API utilise AssemblyAI comme avant.

Quand le service est indisponible, un utilisateur qui a coché le secours passe par AssemblyAI.
Les autres attendent. L'audio reste alors sur le serveur de l'API jusqu'à la transcription ou l'abandon.
Un redémarrage de l'API pendant l'attente perd la tâche : elle est marquée en échec au bout d'une heure.

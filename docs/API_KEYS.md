# Clés d'API

Une clé personnelle permet à un script ou à un agent IA de lire ses propres
transcriptions. Par défaut elle ne modifie rien. Avec le droit « organiser » elle peut
renommer, taguer, nommer les interlocuteurs, modifier le résumé, épingler et archiver.
Aucune clé ne supprime, ne crée d'autres clés ni n'ouvre de route hors `/v1`. Limite : 60 requêtes par minute et par clé,
10 clés actives par compte. Seul le hash SHA-256 de la clé est stocké.

## Gérer les clés (connexion normale requise)

| Endpoint | Rôle |
| --- | --- |
| `POST /api-keys` `{name, organize}` | Crée une clé. Elle n'est affichée qu'à cette réponse. |
| `GET /api-keys` | Liste les clés actives (préfixe, dernière utilisation) |
| `DELETE /api-keys/{id}` | Révoque une clé |

## Lire les données (`Authorization: Bearer mm_...`)

| Endpoint | Rôle |
| --- | --- |
| `GET /v1/transcripts` | Liste/recherche, du plus récent au plus ancien. Filtres : `q` (tous les mots, sans accents ni casse, `"expression exacte"` entre guillemets ; cherche dans le titre, le résumé, le texte, les tags et les interlocuteurs, avec extrait `match`), `tag`, `since`, `until`, `include_archived`, `limit` (≤100), `offset` |
| `GET /v1/transcripts/{id}` | Texte complet avec noms des interlocuteurs ; `timestamps=true` pour `[MM:SS]`, `max_chars=N` pour tronquer |
| `GET /v1/tags` | Tags et nombre de transcriptions |
| `PATCH /v1/transcripts/{id}` | Droit « organiser ». Champs : `title`, `summary`, `tags`, `speakers`, `pinned`, `archived`. Renvoie les valeurs d'avant |
| `GET /v1/transcripts/{id}/changes` | Historique des modifications faites par `/v1`, pour annuler |

```bash
curl -H "Authorization: Bearer mm_..." "https://<api>/v1/transcripts?q=budget&limit=5"
```

Tests : `python scripts/test_api_keys.py`.

## Serveur MCP (pour un agent IA)

`mcp_server/server.py` expose `/v1` à tout client MCP en stdio, avec cinq outils :
`search_transcripts`, `get_transcript`, `list_tags`, `transcript_history` (lecture) et
`organize_transcript` (droit « organiser »). Il est séparé de l'API : ses
dépendances (`mcp_server/requirements.txt`) ne vont pas dans l'image de production.

```bash
python -m venv .venv-mcp && .venv-mcp/bin/pip install -r mcp_server/requirements.txt
```

Déclaration dans le client (Claude Desktop, Claude Code `.mcp.json`, etc.) :

```json
{
  "mcpServers": {
    "memomind": {
      "command": "/chemin/vers/.venv-mcp/bin/python",
      "args": ["/chemin/vers/memomind/mcp_server/server.py"],
      "env": {
        "MEMOMIND_API_URL": "https://<api>",
        "MEMOMIND_API_KEY": "mm_..."
      }
    }
  }
}
```

Tests : `python scripts/test_mcp_server.py`.

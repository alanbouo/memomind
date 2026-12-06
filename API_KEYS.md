# Clés d'API (accès en lecture seule)

Une clé personnelle permet à un script ou à un agent IA de lire ses propres
transcriptions. Elle ne peut rien modifier ni supprimer, ne peut pas créer d'autres
clés et n'ouvre aucune route hors `/v1`. Limite : 60 requêtes par minute et par clé,
10 clés actives par compte. Seul le hash SHA-256 de la clé est stocké.

## Gérer les clés (connexion normale requise)

| Endpoint | Rôle |
| --- | --- |
| `POST /api-keys` `{name}` | Crée une clé. Elle n'est affichée qu'à cette réponse. |
| `GET /api-keys` | Liste les clés actives (préfixe, dernière utilisation) |
| `DELETE /api-keys/{id}` | Révoque une clé |

## Lire les données (`Authorization: Bearer mm_...`)

| Endpoint | Rôle |
| --- | --- |
| `GET /v1/transcripts` | Liste/recherche, du plus récent au plus ancien. Filtres : `q` (titre, résumé, texte, avec extrait `match`), `tag`, `since`, `until`, `include_archived`, `limit` (≤100), `offset` |
| `GET /v1/transcripts/{id}` | Texte complet avec noms des interlocuteurs ; `timestamps=true` pour `[MM:SS]`, `max_chars=N` pour tronquer |
| `GET /v1/tags` | Tags et nombre de transcriptions |

```bash
curl -H "Authorization: Bearer mm_..." "https://<api>/v1/transcripts?q=budget&limit=5"
```

Tests : `python scripts/test_api_keys.py`.

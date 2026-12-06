"""
Serveur MCP (stdio) donnant à un agent IA un accès en lecture seule aux
transcriptions MemoMind de son propriétaire, via une clé d'API (voir API_KEYS.md).

Variables d'environnement :
  MEMOMIND_API_URL  URL de l'API, sans barre finale (ex. https://api.exemple.com)
  MEMOMIND_API_KEY  clé `mm_...` créée avec POST /api-keys
"""
import os
import sys
from typing import Optional

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer(
    "memomind",
    instructions=(
        "Accès en lecture seule aux enregistrements transcrits de l'utilisateur. "
        "Cherchez avec search_transcripts (extraits), puis lisez avec get_transcript."
    ),
)

_client: Optional[httpx.Client] = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        url, key = os.getenv("MEMOMIND_API_URL", "").rstrip("/"), os.getenv("MEMOMIND_API_KEY", "")
        if not url or not key:
            raise RuntimeError("MEMOMIND_API_URL et MEMOMIND_API_KEY doivent être définis")
        _client = httpx.Client(base_url=url, headers={"Authorization": f"Bearer {key}"}, timeout=30)
    return _client


def _get(path: str, params: Optional[dict] = None):
    r = client().get(path, params={k: v for k, v in (params or {}).items() if v is not None})
    if r.status_code == 401:
        raise ToolError("Clé d'API refusée (invalide ou révoquée)")
    if r.status_code == 404:
        raise ToolError("Introuvable")
    if r.status_code == 429:
        raise ToolError("Trop de requêtes, réessayez dans une minute")
    if r.is_error:
        raise ToolError(f"Erreur de l'API MemoMind ({r.status_code})")
    return r.json()


@mcp.tool()
def search_transcripts(
    query: Optional[str] = None,
    tag: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    include_archived: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """Liste ou cherche les transcriptions, de la plus récente à la plus ancienne.

    query cherche dans le titre, le résumé et le texte (un extrait `match` est renvoyé).
    since/until : dates ISO 8601 (2026-11-01 ou 2026-11-01T09:00:00). limit : 100 au plus.
    Le texte complet n'est pas inclus : utilisez get_transcript avec l'id.
    """
    return _get("/v1/transcripts", {
        "q": query, "tag": tag, "since": since, "until": until,
        "include_archived": include_archived or None, "limit": limit, "offset": offset,
    })


@mcp.tool()
def get_transcript(id: int, timestamps: bool = False, max_chars: Optional[int] = None) -> dict:
    """Lit une transcription (noms des interlocuteurs appliqués).

    timestamps=True ajoute [MM:SS] devant chaque passage. max_chars tronque le texte
    (`truncated` vaut alors true) : utile pour les longs enregistrements.
    """
    return _get(f"/v1/transcripts/{int(id)}", {"timestamps": timestamps or None, "max_chars": max_chars})


@mcp.tool()
def list_tags() -> list:
    """Liste les tags de l'utilisateur avec le nombre de transcriptions de chacun."""
    return _get("/v1/tags")


if __name__ == "__main__":
    try:
        client()
    except RuntimeError as e:
        sys.exit(str(e))
    mcp.run()

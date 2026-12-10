"""Live assistant (prototype): short audio segments in, suggestions out. Nothing is stored.

Every segment costs GPU time and API calls. To restrict who can use it, list the
allowed accounts in LIVE_ASSIST_USERS (comma-separated emails).
"""
import json
import os
import re

from api import llm

LIVE_MODEL = os.getenv("LIVE_MODEL", "claude-sonnet-5-5")
MAX_SEGMENT_BYTES = 2 * 1024 * 1024  # a segment is 15 s of 16 kHz audio at most
MAX_CONVERSATION_CHARS = 60_000  # about an hour of talk; older lines are dropped

# What Whisper writes when it is given noise instead of speech.
_NOISE = re.compile(r"sous-titr|merci d'avoir regardé|abonnez-vous|amara\.org|thanks for watching", re.I)
_NOISE_ALONE = {"merci", "gracias", "thank you", "you"}  # only when it is the whole segment

SYSTEM = """Tu es l'assistant en direct d'une personne pendant une conversation (appel avec un client, réunion, entretien). Dans la transcription, « Moi » est cette personne, la seule qui voit ton écran, et « Interlocuteur » est en face. Si les lignes sont marquées « Micro », les voix sont mêlées : déduis qui parle. La transcription est automatique et imparfaite. Moi n'a que quelques secondes pour te lire tout en écoutant.

Après chaque prise de parole, tu décides si tu affiches quelque chose :
- "attente" : l'interlocuteur attend maintenant quelque chose de Moi (une réponse, un avis, une proposition, être rassuré, une aide pour décider), même sans poser de question.
- "anticipation" : quelque chose se profile (une difficulté, une question qui va venir, un malentendu, un besoin différent de celui qui est annoncé) et Moi a intérêt à le savoir maintenant.
- "rien" : dans tous les autres cas, et en particulier pendant les salutations et la mise en contexte, quand l'interlocuteur n'a pas fini son idée, ou quand Moi répond déjà. C'est le cas le plus fréquent : une intervention inutile déconcentre. Ne répète pas ce que tu as déjà affiché.

Si quelqu'un s'adresse à toi directement (« tu m'entends ? », « peux-tu me chercher… »), réponds-lui toujours, avec le type "demande" ; la phrase est alors ta réponse, en 60 mots au plus. Tu ne peux pas chercher sur internet : dis-le en quelques mots et réponds avec ce que tu sais.

titre : 6 mots au plus, ce qui se passe, lisible d'un coup d'œil.
phrase : 30 mots au plus, que Moi peut dire telle quelle.
Tu ne sais de Moi que ce qui est dit ou écrit dans <contexte>. Ne lui fais jamais affirmer ce qu'il a lu ou fait, ni un prix, une date, un nom ou une disponibilité qui n'y figurent pas : propose plutôt une question ou une formulation prudente.
Écris dans la langue de la conversation."""

SCHEMA = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": ["attente", "anticipation", "demande", "rien"]},
        "titre": {"type": "string"},
        "phrase": {"type": "string"},
    },
    "required": ["type", "titre", "phrase"],
    "additionalProperties": False,
}


def allowed(email: str) -> bool:
    users = {u.strip().lower() for u in os.getenv("LIVE_ASSIST_USERS", "").split(",") if u.strip()}
    return not users or (email or "").lower() in users


def clean_segment(text: str) -> str:
    text = " ".join((text or "").split())
    if _NOISE.search(text) or not re.search(r"\w", text) or text.strip(" .!?¡¿").lower() in _NOISE_ALONE:
        return ""
    return text


def assist(lines: list, context: str = "", shown: list = (), ask: str = "") -> dict:
    """What to display now: {"type", "titre", "phrase"}. type "rien" means nothing."""
    conversation = "\n".join(f"{line['who']}: {line['text']}" for line in lines)[-MAX_CONVERSATION_CHARS:]
    prompt = (
        f"<contexte>\n{context.strip() or 'non précisé'}\n</contexte>\n"
        f"<conversation>\n{conversation}\n</conversation>\n"
        f"<deja_affiche>\n{chr(10).join(shown) or 'rien'}\n</deja_affiche>"
    )
    if ask.strip():
        prompt += f"\nMoi te demande maintenant : « {ask.strip()} ». Réponds toujours, avec le type \"demande\"."
    response = llm._client().messages.create(
        model=LIVE_MODEL,
        max_tokens=2000,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    if response.stop_reason == "refusal":
        return {"type": "rien", "titre": "", "phrase": ""}
    return json.loads(next(b.text for b in response.content if b.type == "text"))

# État et prochaines étapes — MemoMind

Ce fichier reflète l'état actuel ; l'historique est dans git. Il est le point
d'entrée d'une session de travail sur ce dépôt. Les actions qui attendent Alan
sont dans `rappels.md` du dépôt de pilotage, pas ici.

## Statut

En production, en exploitation : pas d'heures de build produit, seulement des
corrections et la prochaine build.

App Store : https://apps.apple.com/fr/app/memomind-m%C3%A9mos-vocaux-ia/id6825675614
(en ligne, constaté par Alan le 2026-11-01). Version publiée : 1.0, mise en ligne le
2026-10-31 (API iTunes, relevé du 2026-11-01).

## Ce que contient la version publiée

Dernière build iOS sur Expo : build 3 (1.0.0) du 2026-10-22, commit `22d409c`.
Aucune build cloud ultérieure. Si rien n'a été construit en local depuis (non
vérifié), la 1.0 ne contient pas `50adc1b`.

Le projet n'a pas `expo-updates` : le code mobile n'atteint les téléphones que par
une nouvelle build. Le code serveur part à chaque push sur `main` (Coolify, dit par
Alan le 2026-11-02).

## Changements mobiles en attente de la prochaine build

Version 1.0.1 posée par `638c7d6`, numéro de build attribué par EAS.

- `50adc1b` (2026-10-29), côté mobile : phrase de consentement IA (`AiConsent.tsx`),
  qui mentionne la recherche web ; reprise après coupure réseau, sans l'erreur
  « network connection was lost ».
- Fichiers importés (partage ou choix de fichier) gardés comme des enregistrements :
  le lecteur et les passages cliquables fonctionnent aussi pour eux. Non exécuté sur
  un appareil. Les formats qu'iOS ne lit pas resteraient sans lecture, ce qui n'est
  pas vérifié pour un message vocal `.opus` ou `.ogg` (WhatsApp, Telegram).

Règle des builds iOS : `backlog-projets.md` du dépôt de pilotage.

## Accès par API et agent IA (2026-12)

Un utilisateur peut ouvrir ses transcriptions à un script ou à un agent IA. Détails :
`API_KEYS.md`.

- Clés personnelles `mm_...`, gérées sur le web (Réglages → Accès API), pas sur mobile.
- Routes `/v1` (`api/v1.py`) : lecture ; avec le droit « organiser », renommer, taguer,
  nommer les interlocuteurs, modifier le résumé, épingler, archiver (annulable).
- Serveur MCP `mcp_server/` : programme local en stdio, lancé par le client MCP depuis
  ce dépôt (`.venv-mcp`). Il ne se déploie pas ; la proposition de Vercel de déployer
  `mcp_server` est à ignorer.
- API : `https://api.memomind.space`. Lecture constatée en réel le 2026-12-08.

## Décisions prises

- Le chat part de la transcription, utilise ses connaissances générales quand la
  demande dépasse l'enregistrement (en distinguant les deux), et lance une recherche
  web seulement quand c'est nécessaire (3 au maximum par réponse).
- Pas d'interrupteur de recherche web, ni sur mobile ni sur le web : le modèle décide.
- Aucune clé d'API ne peut supprimer, ni toucher au compte ou aux clés.
- La recherche `/v1` se fait en Python (`utils/search.py`) : même comportement sur SQLite
  et PostgreSQL, sans extension. À revoir si un compte accumule beaucoup de texte.

## Ouvert

- Les prompts déjà enregistrés par les utilisateurs gardent l'ancien texte (leur
  réglage contient une copie) ; ils doivent re-sélectionner le préréglage.
- Le chat invité passe par le même code et dispose donc aussi de la recherche web.
- `scripts/test_speaker_naming.py` échoue : il utilise `User.username`, qui n'existe plus.
- La page de confidentialité n'a pas été relue au regard de l'accès par API.
- L'historique des modifications faites par l'API n'est pas affiché sur le web.

## Non constaté

- Aucune requête réelle n'a été faite avec la recherche web.
- Droit « organiser » : aucune modification faite par nous sur des données réelles ; la
  case à cocher n'a pas été revue dans un navigateur.
- Recherche `/v1` par mots : testée sur SQLite seulement, temps de réponse non mesuré
  sur la base de production.
- Réussite des déploiements de `50adc1b` et de `16c5e7b` (correctif `pause_turn`).
- Enregistrement web (invité, pause) : testé dans Chrome avec un flux audio généré et
  une API simulée. Ni vrai micro, ni Safari, ni transcription réelle par le serveur.

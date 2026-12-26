# Skydive Claude

Contrôle vocal de Windows, en français, avec Claude. Tu parles, il regarde la fenêtre affichée, déplace la souris, clique et écrit.

« Claude, va sur YouTube et mets une vidéo de Squeezie » : le curseur va sur le navigateur, tape l'adresse, remplit la recherche et clique sur la première vidéo.

## Installation

Il faut Windows 11, Python 3.10 en 64 bits et un micro. Une carte NVIDIA est conseillée pour la transcription ; sans elle, un modèle plus léger tourne sur le processeur.

~~~powershell
pip install -r requirements.txt
.\build.ps1
huggingface-cli download mobiuslabsgmbh/faster-whisper-large-v3-turbo
~~~

`build.ps1` compile `mains.exe` avec le compilateur C# livré avec Windows. Les modèles Whisper sont lus depuis le cache local, donc il faut les télécharger une fois.

Pour comprendre les demandes, l'app utilise Claude Sonnet par l'intermédiaire de Claude Code, avec ton propre compte. Installe Claude Code, connecte-toi, puis lance `lancer.cmd`. Au premier démarrage, `config.exemple.json` est copié en `config.json`.

## Utilisation

Commence par « Claude » ou « Skydive ». Après une réponse, tu as douze secondes pour enchaîner sans répéter le nom.

| Tu dis | Il fait |
| --- | --- |
| ouvre Discord | clique dans la barre des tâches, ou passe par le menu Démarrer |
| mets Spotify sur mon deuxième écran | déplace la fenêtre |
| écris coucou | remplit le champ de message et envoie |
| désactive la caméra de Léo | clic droit sur la personne dans Discord, puis « Disable Video » |
| baisse Spotify | baisse le son de cette appli seulement |
| résume cette page | lit le texte de la page et répond |
| fais-moi un donut avec du glaçage | le construit dans Blender |
| fais une intro avec mon pseudo | la crée dans After Effects |
| quand je dis bagarre, ouvre Steam et Discord | retient ta commande |

« Stop » ou Échap arrête tout. Ctrl+Alt+Espace ferme le micro. Un clic droit sur la manche à air, en bas de l'écran, ouvre le menu.

## Blender et After Effects

Dis « ouvre Blender » : il s'ouvre avec `ponts/pont_blender.py`, qui reçoit les scripts. Un Blender ouvert autrement n'est pas relié. Ctrl+Z annule ce qui vient d'être fait, et un script raté est retiré tout seul.

Pour After Effects, coche une fois « Autoriser les scripts à écrire des fichiers et à accéder au réseau » dans Préférences, Scripts et expressions.

Les scripts n'ont pas accès aux fichiers, aux réglages ni à Windows. Le contrôle est dans `ponts/__init__.py`.

## Tes commandes

À la voix : « quand je dis …, tu … », « mes commandes », « oublie la commande … ». Elles sont gardées dans `mes_commandes.json`.

À la main : `commandes.json` contient des listes d'ordres, relues à chaque demande. Les raccourcis clavier de chaque appli sont dans `raccourcis.py`.

## Garde-fous

- Il refuse de payer, de taper un mot de passe et de passer un captcha.
- Il demande avant de supprimer, d'installer ou d'éteindre le PC.
- Il ne clique pas dans les jeux à anti-triche.
- Un message dicté part sans confirmation.

## Vie privée

La voix est transcrite sur le PC et n'en sort pas. À chaque demande, le texte de la demande et celui de la fenêtre affichée sont envoyés à Anthropic. Avec `"cerveau": "local"`, tout reste sur la machine : il faut alors `llama-server` et un modèle GGUF, dont les chemins sont dans `config.json`. `"auto"` prend Claude, puis le modèle local s'il ne répond pas.

## Réglages

| Clé de config.json | Rôle |
| --- | --- |
| cerveau | claude, local ou auto |
| modele_claude, effort_claude | le modèle et sa réflexion : low va plus vite, high réfléchit plus |
| micro | début du nom du micro ; vide, l'app choisit |
| navigateur | celui à ouvrir quand aucun n'est affiché |
| souris_visible | false ouvre directement par Windows, plus vite |
| fin_nette_ms, silence_ms, hesitation_ms | silence attendu avant d'agir |

La recherche de fichiers et l'état du PC (« trouve mon CV », « mon PC rame ») demandent un programme séparé, qui n'est pas dans ce dépôt. Son chemin se met dans `outil_fichiers`. Le reste fonctionne sans lui.

## Tests

~~~powershell
python -B lance_tests.py
~~~

Ils tournent sans micro et sans toucher à la souris. Le dossier `essais` contient des essais plus longs, avec de vrais modèles.

Projet personnel, sans lien avec Anthropic ni OpenAI.

# Passer l'avancement et l'audio d'une machine à l'autre

Depuis le 2026-12-08, l'avancement (les registres JSON, dans git) et l'audio du jeu (l'archive des voix d'une Release
GitHub) passent d'une machine à l'autre par GitHub, sans copie à la main. Les scripts passent par la connexion de `gh`
(`gh auth login`), en HTTPS : une clé SSH protégée par une phrase de passe ne se tape pas dans un shell sans terminal.

## Sur la machine qui a généré (le PC, souvent)

```bash
tools/voices_release.sh            # --dry-run pour voir sans rien publier ; --notes notes.md pour une nouvelle version
```

1. Refuse si une boucle qui écrit de l'audio tourne.
2. Refait `data/game_voices.lua` et l'index, lance `tools/check.sh`.
3. Commite les registres (`data/voices.json`, `data/zones/**`) s'ils ont changé et pousse `main` (refuse si `main` est
   en retard : `git pull --ff-only` d'abord).
4. Fabrique les deux archives (`tools/package_addon.ts`, Node 22.6 ou plus) : l'addon et les voix (`AllianceEpique_Voix`).
5. Publie la Release de la version du TOC (`v<version>`). Si elle existe déjà, ses archives sont remplacées : c'est une
   mise à jour des voix dans la même version. Pour une nouvelle version : changer `## Version` dans le TOC, commiter,
   puis relancer avec `--notes`.

## Sur l'autre machine (le Mac, celle du jeu)

```bash
tools/voices_pull.sh               # --tag vX.Y.Z pour une Release précise ; --no-pull sans git pull
```

1. `git pull --ff-only` : les registres.
2. Télécharge l'archive des voix de la dernière Release et **fusionne** son audio dans `addon/ForeverSpeech/audio/` :
   fichiers ajoutés ou remplacés, les autres gardés (les répliques d'Elise faites sur le Mac restent).
3. Refait l'index.
4. Redémarrer complètement le jeu (un fichier remplacé n'est entendu qu'après un redémarrage, S2).

Sur la machine de développement, le jeu lit le dossier du projet (`tools/link_addon.sh`) : ne pas y installer en plus
`AllianceEpique_Voix`, sinon l'addon lit tout son audio dans ce dossier (`Index.FileFor`) et plus dans celui du projet.

## Ce qui ne passe pas

- Les masters FLAC (`data/audio/`) et les voix modèles (`data/voices/samples/`) restent sur la machine qui les a
  faits : ils ne servent qu'à générer ou réencoder, pas au jeu. Pour générer sur l'autre machine, les copier à part.
- Les peintures de zone (`media/zones/`, non versionnées) : elles sont dans l'archive de l'addon de chaque Release.

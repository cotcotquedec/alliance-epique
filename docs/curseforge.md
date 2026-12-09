# Alliance Épique sur CurseForge

Le kit pour créer le projet et y déposer l'addon (préparé le 2026-11-05). **Le projet existe** : n° 1785582, créé le
2026-11-05 avec le compte du joueur (https://authors.curseforge.com/#/projects/1785582/files). La création du projet et l'envoi des fichiers
se font avec le compte CurseForge du joueur, dans l'espace auteur du site. Les archives se construisent avec
`node tools/package_addon.ts` (README, « Installer » ; CLAUDE.md, « Releases »).

## Le projet

| Champ | Valeur |
|---|---|
| Jeu | World of Warcraft |
| Nom | Alliance Épique |
| Adresse (slug) | `alliance-epique` |
| Résumé (**en anglais**, exigé) | Your companion for the Alliance on WoW Forever: quests read aloud in French by their own NPCs, Elise the narrator, and comfort that keeps the game's look. |
| Catégorie principale | Quests & Leveling (à choisir dans la liste du site) |
| Autres catégories | Audio & Video, Roleplay |
| Licence | MIT |
| Code source | https://github.com/cotcotquedec/alliance-epique |
| Logo | `dist/curseforge/logo.png` (400 × 400, l'icône de l'addon) |
| Langue | Français (client frFR) |

**Les relations** (dans les réglages du projet, ou à l'envoi de chaque fichier) : FlareUI, **dépendance optionnelle**
(pas « Required » : l'addon garde l'apparence du jeu sans lui). Le TOC le dit aussi (`## OptionalDeps: FlareUI`).

**La version de jeu** (à l'envoi de chaque fichier) : le groupe « WoW Forever », version **1.60.1** (le client, interface
`16001`). **La distribution** aux applications tierces : autorisée.

**Le fichier à envoyer** : `dist/AllianceEpique-<version>-<date>.zip` (l'addon seul, sans les voix). Jamais l'archive
des voix (1 Go) : elle est jointe aux Releases GitHub (depuis le 2026-12-08), et la description y renvoie.

**Ce que CurseForge exige** (appris le 2026-11-05) :

- le résumé en anglais ; la description commence donc par un paragraphe anglais, puis le texte français ;
- **tout le contenu du zip dans un seul dossier** : un fichier posé à côté du dossier `ForeverSpeech` (le premier
  `LISEZMOI.txt`) a fait refuser la première 0.3.0 (« This ZIP contains files at the top level ») ; le LISEZMOI est
  maintenant dans le dossier ;
- le fichier se choisit à la main (« Choose File ») : l'outil de navigateur de Claude ne joint pas plus de 10 Mo.

## La description

Le texte à coller dans la description du projet (anglais puis français ; à jour le 2026-12-09 : les voix sur GitHub, la fenêtre simplifiée, Queston Forever) :

```markdown
**Your companion for the Alliance, on World of Warcraft Forever.** A French-language addon: quests read aloud by the NPC who gives them, Elise the narrator, and comfort that keeps Blizzard's look.

- **Quests read aloud in French**, each NPC with a voice of its own (race, age, role), when you accept a quest and when you turn it in; NPC dialogues too. Works with the game's quest windows and with Dialogue UI.
- **Elise, the narrator**: she introduces each zone, has a word at each level gained (one story from level 2 to 60), and reads the world's books and plaques.
- **The quest window**: the NPC, the quest's title and level, the playback buttons, a play list; a play button on each quest of the tracker (the game's, FlareUI's or Queston Forever's) and of the quest log.
- **Comfort**: the interface fades while you walk (the minimap stays), an emote wheel, professions as tabs next to the minimap.

**The voices** (about 1 GB) are not in this download: get the voices archive from the latest release on GitHub, [github.com/cotcotquedec/alliance-epique/releases/latest](https://github.com/cotcotquedec/alliance-epique/releases/latest) (under "Assets"), and unzip it into the AddOns folder: it adds a folder of its own, AllianceEpique_Voix, that addon updates never touch. Without them, the addon reads the texts with the game's speech synthesis. French client and Alliance quests only. Best with FlareUI (optional). Fan project, not affiliated with Blizzard. Source code: https://github.com/cotcotquedec/alliance-epique (MIT licence).

---

**Ton compagnon pour l'Alliance, sur World of Warcraft Forever.**

Alliance Épique accompagne ton aventure côté Alliance, en français, sans changer l'esprit du jeu : l'interface reste celle de Blizzard, ce qui s'ajoute t'accompagne sans te distraire.

### Ce qu'il fait

- **Les quêtes lues à voix haute**, en français, par le personnage qui les donne : une voix par PNJ, accordée à sa race, à son âge et à son rôle. Le début d'une quête quand tu l'acceptes, sa fin quand tu la rends, avec les fenêtres du jeu comme avec Dialogue UI. Les dialogues des PNJ aussi.
- **Elise, la narratrice** : une sentinelle elfe de la nuit qui présente chaque zone, a un mot à chaque niveau gagné (une seule histoire du niveau 2 au niveau 60), et lit les livres et les plaques du monde.
- **La fenêtre de quête** : le PNJ, le titre et le niveau de la quête, les boutons de lecture, une liste de lecture ; un bouton de lecture sur chaque quête du suivi (celui du jeu, de FlareUI ou de Queston Forever) et du journal.
- **Du confort** : l'interface qui s'efface quand tu marches (la mini-carte reste), la roue d'émotes, les métiers en onglets à côté de la mini-carte, l'annonce au groupe des quêtes terminées.

Tout se règle dans Échap > Options > AddOns > Alliance Épique, ou avec `/fs options`.

### Les voix

Les voix (environ 1 Go) ne sont pas dans ce téléchargement. Elles sont sur GitHub : **[télécharger les voix](https://github.com/cotcotquedec/alliance-epique/releases/latest)**, l'archive `AllianceEpique-audio-…zip` dans « Assets » de la dernière version.

1. Fermer le jeu.
2. Décompresser l'archive dans `World of Warcraft/_forever_/Interface/AddOns/` : elle y ajoute le dossier `AllianceEpique_Voix`, à côté de l'addon. Les mises à jour de l'addon n'y touchent pas.
3. Nouvelles voix : supprimer l'ancien dossier `AllianceEpique_Voix` avant de décompresser la nouvelle archive.
4. Relancer le jeu.

Sans elles, l'addon lit les textes avec la synthèse vocale du jeu.

### Avec FlareUI

Alliance Épique est pensé avec [FlareUI](https://www.curseforge.com/wow/addons/flareui) : quand il est installé, la fenêtre se colle à son suivi des quêtes et en prend l'apparence. Sans lui, l'addon garde l'apparence du jeu.

Pour le client français et les quêtes de l'Alliance. Projet de fan, sans lien avec Blizzard. Code : [github.com/cotcotquedec/alliance-epique](https://github.com/cotcotquedec/alliance-epique) (licence MIT).
```

## Le journal de la version 0.3.0

Le texte à coller à l'envoi du fichier :

```markdown
Première version sur CurseForge.

- Le nom Alliance Épique dans le jeu ; une page de présentation et la licence MIT.
- FlareUI : la fenêtre se colle à son suivi des quêtes et en prend l'apparence (cadre, polices, bronze, icônes) ;
  sans FlareUI, l'apparence du jeu.
- L'avancement de chaque membre du groupe sous les objectifs.
- L'interface s'efface quand tu marches ou voles en griffon (la mini-carte reste), revient à l'arrêt et en combat.
- Un onglet par métier appris sur le côté du sac, grisé loin de son atelier.
- Les voix livrées à part, dans leur propre dossier (AllianceEpique_Voix).
- Retiré : le bandeau du bas (niveau et or).
```

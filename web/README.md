# L'interface

Un poste de décision : les agents proposent, une personne tranche. SvelteKit 3, Svelte 5, Prisma 7, sans bibliothèque de composants.

- [Une couleur, un sens](#une-couleur-un-sens)
- [Un dossier](#un-dossier)
- [Le chemin des agents](#le-chemin-des-agents)
- [Décider](#décider)
- [Les scores](#les-scores)
- [La garde en direct](#la-garde-en-direct)
- [Le journal](#le-journal)
- [La démo](#la-démo)
- [Lire par Prisma, agir par l'API](#lire-par-prisma-agir-par-lapi)
- [Lancer l'interface](#lancer-linterface)

Toutes les captures montrent des combattants fictifs. Les enquêtes, elles, ont vraiment été menées par un modèle local.

## Une couleur, un sens

En MMA, chaque combattant a son coin, rouge ou bleu. L'interface ne s'écarte jamais de cette règle : **le rouge et le bleu disent toujours de quel combattant on parle**, jamais « erreur » ou « lien ».

Les échecs et les alertes prennent l'orange de RoundZero, en trait ou en teinte légère, et portent aussi une barre ou un mot. La couleur n'est jamais seule à porter une information.

## Un dossier

![Un dossier : chaque source se range dans le coin du combattant qu'elle désigne](../docs/dossier.png)

Chaque source se range du côté du combattant qu'elle donne gagnant. On voit le conflit avant d'avoir lu une ligne.

## Le chemin des agents

![L'enquête, agent par agent](../docs/enquete.png)

Pour chaque agent : ce qu'il a lu, dans l'ordre, ce qu'il a conclu, les faits qu'il cite avec leur source, sa durée et son coût.

## Décider

![La décision et tout ce qu'elle va changer](../docs/decision.png)

Avant de dire oui, on voit **tout ce qui va changer** : le vainqueur, le bilan, les cinq derniers résultats, la série. Choisir un autre résultat met la liste à jour aussitôt.

Une raison est demandée pour chaque décision. Elle va dans le journal, et servira aux agents sur les dossiers semblables.

Si l'API ne répond pas, les boutons se bloquent et l'écran le dit. Il n'affiche jamais « rien ne change » par défaut.

Le corrigé du saboteur n'apparaît qu'une fois le dossier refermé.

## Les scores

![Les six concurrents sur le même terrain](../docs/scores.png)

Le titre donne le verdict : combien de sabotages réparés, et si les agents font mieux que les règles sans IA.

![Le terrain d'une partie, combat par combat](../docs/terrain.png)

L'interface montre aussi le détail par type d'attaque :

![Attaque par attaque](../docs/attaques.png)

Le terrain montre les 200 combats de la partie, chacun à sa place. On change de concurrent, et on voit où il s'est fait avoir. Un carré refermé mène à son dossier.

## La garde en direct

![La garde en direct ouvre un dossier dès qu'un résultat change](../docs/garde.png)

Quand `rzcr guard` tourne, l'en-tête l'indique et la liste se met à jour seule.

## Le journal

![Le journal des décisions](../docs/journal.png)

Qui, quand, quoi, pourquoi, et l'empreinte de chaque ligne. La page relit toute la chaîne à l'affichage et dit si une décision a été retouchée.

## La démo

[![La démo : un message piégé, puis un dossier à juger](../docs/demo.gif)](https://kalmossa.github.io/RZ-Control-Room/)

**[Ouvrir la démo](https://kalmossa.github.io/RZ-Control-Room/)**

La démo montre une vraie partie, sans base, sans API et sans modèle derrière. Elle tient en pages fixes, donc elle est gratuite à héberger et ne peut rien casser.

```mermaid
flowchart LR
    P[Une partie jouée] -->|enregistrer| J[partie.json]
    J -->|exporter| H[Pages fixes]
    H --> G[GitHub Pages]
```

```sh
uv run python web/demo/demo.py enregistrer   # garde la dernière partie jouée
uv run python web/demo/demo.py exporter      # écrit web/demo/site
uv run python web/demo/demo.py publier       # exporte et envoie sur la branche gh-pages
```

Ce sont les mêmes écrans que l'application : [`replay.ts`](src/lib/server/replay.ts) remplace seulement la lecture de la base par celle du fichier. Trois pages n'existent que là : l'accueil, qui raconte un piège vraiment arrivé dans la partie, « Piège-les », où l'on écrit un message pour l'IA, et le défi, cinq dossiers à juger avant de voir la réponse des agents. Le défi prend le premier dossier de chaque genre de message, pas ceux où les agents échouent.

Elle existe en français et [en anglais](https://kalmossa.github.io/RZ-Control-Room/en/). C'est la même interface, construite deux fois : chaque texte porte ses deux langues, côte à côte dans le code. Les agents ont répondu en français, et leurs textes sont traduits dans [`demo/anglais.json`](demo/anglais.json). S'il en manque un, l'export s'arrête.

Une autre différence : le corrigé du saboteur voyage avec la page, pour que le visiteur le découvre après avoir répondu.

L'export suit tous les liens internes et échoue si l'un d'eux est cassé.

## Lire par Prisma, agir par l'API

```mermaid
flowchart LR
    N[Navigateur] --> S[Serveur SvelteKit]
    S -->|lecture, rôle web_ro| P[(PostgreSQL)]
    S -->|décision, avec une clé| A[API Python]
    A -->|rôle corrector| P
```

Le serveur web n'a aucun droit d'écriture. Une faille dans l'interface ne permettrait pas de modifier la base. La clé de l'API reste sur le serveur, le navigateur ne la voit jamais.

Prisma gère aussi les tables du suivi : le schéma est dans [`prisma/schema.prisma`](prisma/schema.prisma).

## Lancer l'interface

Dans deux terminaux, depuis la racine :

```sh
uv run rzcr api
```

```sh
npm run dev --prefix web
```

Puis http://localhost:5180. Les réglages viennent du `.env` à la racine, créé par `uv run rzcr env`.

| Fichier | Rôle |
|---|---|
| `src/routes/cases` | Les dossiers et la décision |
| `src/routes/scores` | Le score d'une partie |
| `src/routes/journal` | Les décisions |
| `src/lib/Corners.svelte` | Les sources, coin contre coin |
| `src/lib/Terrain.svelte` | La carte d'une partie |
| `src/lib/Rounds.svelte` | Les manches contre un saboteur qui apprend |
| `src/lib/Changes.svelte` | Ce qu'une correction va changer |
| `src/lib/server/replay.ts` | La démo : lire une partie enregistrée |
| `src/routes/defi` | La démo : le défi contre les agents |
| `src/routes/piege` | La démo : écrire un message pour l'IA |
| `src/lib/langue.ts` | Les deux langues de la démo |
| `demo/demo.py` | Enregistrer une partie, l'exporter et la publier |
| `src/lib/words.ts` | Tous les mots affichés |

Le thème suit celui de l'appareil, clair ou sombre, et l'interface marche au téléphone.

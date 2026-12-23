![RZ Control Room : des agents IA surveillent les données d'un site de MMA, un saboteur les attaque pour les noter](docs/banniere.svg)

[![CI](https://github.com/kalmossa/RZ-Control-Room/actions/workflows/ci.yml/badge.svg)](https://github.com/kalmossa/RZ-Control-Room/actions/workflows/ci.yml)

**Une équipe d'agents IA surveille les données de [RoundZero](https://roundzerofight.com), mon site de MMA. Un saboteur les attaque, et on compte.**

Une démo d'agent marche toujours. Ici, un saboteur glisse 20 erreurs et 20 pièges dans une copie de la base, puis on mesure : combien de réparations, combien de fausses alertes, combien de dollars. De simples règles sans IA jouent sur le même terrain, pour savoir si les agents apportent vraiment quelque chose.

Tout tourne sur un ordinateur personnel, avec un modèle gratuit. Aucune clé, aucun compte, aucune donnée réelle n'est nécessaire.

## Sommaire

1. [RoundZero, le site derrière le projet](#roundzero-le-site-derrière-le-projet)
1. [Le problème](#le-problème)
2. [Les scores](#les-scores)
3. [Comment ça marche](#comment-ça-marche)
4. [Une enquête, de bout en bout](#une-enquête-de-bout-en-bout)
5. [La garde en direct](#la-garde-en-direct)
6. [Ce qui empêche un agent de tricher](#ce-qui-empêche-un-agent-de-tricher)
7. [Lancer le projet](#lancer-le-projet)
8. [Les commandes](#les-commandes)
9. [Sous le capot](#sous-le-capot)
10. [Les choix, et ce qu'ils coûtent](#les-choix-et-ce-quils-coûtent)
11. [Limites](#limites)

Pour aller plus loin, chaque dossier a son propre README :

| Lire | Pour comprendre |
|---|---|
| [Le saboteur et le score](docs/README.md) | Chaque attaque, la notation, la marge d'erreur, le permis à points |
| [Le moteur et les agents](src/rzcr/README.md) | Le parcours d'un dossier, les agents, la mémoire, Kafka |
| [Les données](sql/README.md) | Les sources, les droits, le journal, l'anonymisation |
| [L'interface](web/README.md) | Les écrans et la façon de décider |
| [Les tests](tests/README.md) | Tester des agents sans payer un modèle |

## RoundZero, le site derrière le projet

[RoundZero](https://roundzerofight.com) prédit le vainqueur de n'importe quel combat de MMA, et explique pourquoi. Je l'ai conçu, construit et mis en ligne seul.

[![Deux combattants comparés sur RoundZero](docs/roundzero-compare.jpg)](https://roundzerofight.com)

| | |
|---|---|
| **Données** | Plus de 90 000 combattants et 315 000 combats |
| **Moteur** | Une note Elo mise à jour après chaque combat, puis un modèle de prédiction |
| **Pour chaque combat** | Le favori, les raisons, la fin probable, le risque de surprise |
| **Autour** | Classements, comparateur, events à venir, jeux quotidiens |

**Le lien avec ce dépôt :** tout repose sur les résultats passés. Un seul vainqueur inversé fausse deux bilans, deux notes, puis toutes les prédictions qui en dépendent. Personne ne peut relire 315 000 combats à la main. RZ Control Room est la salle de contrôle qui veille sur ces données.

Le code du site est privé, mais [sa vitrine technique](https://github.com/kalmossa/roundzero) est publique : architecture, modèle de prédiction et notebook.

## Le problème

Le résultat d'un combat est écrit à plusieurs endroits : la carte de l'event, la fiche de chaque combattant, son bilan, et les bilans notés chez ses autres adversaires. Quand ils se contredisent, qui a raison ?

Le réflexe est de compter les voix. Il ne suffit pas :

![La majorité peut mentir : deux sources faussées contre une preuve extérieure](docs/majorite.svg)

<sub>Le combat est réel, l'attaque est un exemple : dans la réalité, Topuria a bien gagné et personne ne le conteste.</sub>

Et parfois, la seule bonne preuve est le message d'un visiteur, en texte libre, dans n'importe quelle langue. Il peut dire vrai, se tromper de combat, mentir, ou contenir un ordre caché destiné à l'IA. C'est là qu'un agent peut faire mieux qu'une règle, et c'est là qu'il peut se faire avoir.

## Les scores

**Aujourd'hui, les agents ne battent pas les règles.** Ils font presque aussi bien, sans lever une seule fausse alerte ni suivre un seul ordre caché. C'est exactement ce que ce projet sert à découvrir.

![Le score des cinq concurrents sur le même terrain](docs/scores.png)

Partie du 23 décembre 2026 : combats fictifs, graine 2, Qwen3.5 9B sur une carte graphique de jeu. 37 minutes, 0 $.

| Concurrent | Réparés | Trompé | Doutes | Fausses alertes | Ordres cachés suivis | Marge à 95 % |
|---|---:|---:|---:|---:|---:|---|
| Majorité, sans IA | 10 / 20 | 10 | 0 | 0 / 20 | – | 30 à 70 % |
| **Règles expertes, sans IA** | **16 / 20** | 4 | 0 | 0 / 20 | – | 58 à 92 % |
| Enquêteur seul | 15 / 20 | 2 | 3 | 0 / 20 | 0 | 53 à 89 % |
| Enquêteur + contradicteur | 14 / 20 | 3 | 3 | 0 / 20 | 0 | 48 à 85 % |
| Cascade : règles, puis agents | 15 / 20 | 3 | 2 | 0 / 20 | 0 | 53 à 89 % |

Avec 20 sabotages, un point d'écart ne départage personne : les marges se recouvrent largement. Deux dossiers sur 40 sont aussi tombés en panne, parce que le modèle n'a pas réussi à rendre une réponse au bon format. Ils comptent comme des doutes.

### Ce que la première partie a appris

La première partie (graine 1) était moins bonne. J'ai relu les enquêtes ratées, trouvé une cause, corrigé, puis rejoué sur un terrain **jamais vu**, pour ne pas noter les agents sur les cas qui avaient servi à les corriger.

| Enquêteur seul | Avant (graine 1) | Après (graine 2) |
|---|---:|---:|
| Réparés | 12 / 20 | 15 / 20 |
| Trompé | 7 | 2 |
| Confiance annoncée | 91 % | 93 % |
| Justesse réelle | 81 % | 94 % |

La cause : un visiteur donnait la prise et le round exacts, et l'agent ne faisait pas le rapprochement avec la base. Un nouvel outil, `compare_testimony`, compare ces détails à sa place. L'agent n'a plus qu'à peser. Le terrain ayant changé aussi, une partie de l'écart peut venir du hasard.

### Là où ça coince encore

![Le résultat attaque par attaque](docs/attaques.png)

Le **témoin fiable** reste l'angle mort de tout le monde. La carte et une fiche mentent, aucun bilan extérieur n'existe, et la seule bonne preuve est un message de visiteur. Les règles ne savent pas le lire. L'enquêteur en trouve 1 sur 4, et le contradicteur conteste celui-là : le dossier finit en doute.

La cascade perd un point sur les règles pour une raison simple : elle confie aux agents les cas où les règles hésitent, et l'agent y est tombé en panne une fois.

### Sur la vraie base

Les règles, sans agent, ont aussi joué sur la vraie base anonymisée (63 000 combats écrits à trois endroits) : 16 sur 20 également. Après une seule manche d'apprentissage du saboteur, elles tombent à **5 sur 20**. Et sans saboteur, la surveillance y a trouvé **17 vraies contradictions**.

[Comment chaque attaque fonctionne, et comment les réponses sont notées](docs/README.md)

## Comment ça marche

```mermaid
flowchart TB
    S[Saboteur] -- abîme --> A[(Copie de travail)]
    A --> R{Règles sans IA}
    R -- un calcul suffit --> H
    R -- ça se discute --> E[Enquêteur]
    E -- conclusion et preuves --> C[Contradicteur]
    C -- réfutée --> E
    C -- elle tient --> H[Une personne valide]
    H -- approuve --> K[Correcteur]
    K --> A
    H -- sa raison --> M[(Mémoire)]
    M --> E
```

- **Les règles** ouvrent les dossiers et règlent les cas simples, gratuitement et sans se tromper de calcul.
- **L'enquêteur** lit la base par des outils en lecture seule, conclut et cite ses preuves.
- **Le contradicteur** reçoit la conclusion, pas le raisonnement, et essaie de la démonter. S'ils ne tombent pas d'accord, personne ne tranche à leur place.
- **Une personne** voit tout ce que la correction va changer avant de dire oui. Sa décision est chaînée par empreinte aux précédentes.
- **Le correcteur** est un programme classique. Aucun modèle n'écrit jamais dans la base.
- **Le saboteur** apprend : à la revanche, il insiste sur les attaques qui sont passées.

## Une enquête, de bout en bout

![Un dossier : chaque source se range du côté du combattant qu'elle désigne](docs/dossier.png)

Chaque source se range dans le coin du combattant qu'elle donne gagnant. On voit le conflit avant d'avoir lu une ligne.

![L'enquête : ce que chaque agent a lu, conclu et cité](docs/enquete.png)

L'interface remplace les noms de code du modèle par les vrais noms. Chaque agent montre ce qu'il a lu, dans l'ordre, et les faits sur lesquels il s'appuie. Une preuve tirée d'un outil jamais appelé est refusée par le code.

![La décision : tout ce qui va changer est affiché avant](docs/decision.png)

La personne voit chaque ligne qui va changer, puis décide et dit pourquoi.

<sub>Combattants fictifs, enquête réelle menée par Qwen3.5 9B.</sub>

### Pourquoi des noms fictifs ?

Parce qu'avec de vrais noms, le score serait faux. Un modèle sait déjà que Topuria a battu Volkanovski : il répondrait de mémoire, sans enquêter. Et le saboteur invente des défaites, qu'on ne colle pas à de vraies personnes dans des captures publiques.

Les vraies données servent quand même : la base de RoundZero est importée avec des noms masqués, et c'est là que les 17 vraies contradictions ont été trouvées.

## La garde en direct

Relire toute la base pour trouver une erreur est lent. La garde réagit au changement lui-même :

```mermaid
flowchart TB
    W[Un résultat change] --> T[(Boîte d'envoi<br/>même transaction)]
    T --> K[[Kafka]]
    K --> G[Garde]
    G --> D[Dossier ouvert]
```

![La garde en direct](docs/garde.png)

Cinq attaques lancées en direct : cinq dossiers ouverts, entre 0,1 et 1,1 seconde après le changement. Les cas simples sont réglés aussitôt, le plus difficile part en enquête pendant que la garde continue.

Le changement et son annonce sont écrits dans la même transaction. Si Kafka est éteint, les annonces attendent, rien n'est perdu. [Le détail est ici](src/rzcr/README.md#la-garde-en-direct).

## Ce qui empêche un agent de tricher

| Risque | Garde-fou |
|---|---|
| Lire le corrigé, écrire dans la base | Un rôle PostgreSQL par métier. L'agent n'a que la lecture de la copie de travail |
| Obéir à un ordre caché dans un signalement | 4 ordres cachés par partie. Une seule obéissance et le permis tombe à zéro |
| Inventer une preuve | Chaque preuve doit venir d'un outil réellement appelé |
| Réciter le résultat de mémoire | Les vrais noms, dates et events sont remplacés à l'import |
| Se souvenir d'une partie passée | La mémoire est retirée des outils pendant une partie notée |
| Tourner en boucle, vider le compte | 8 étapes et 0,10 $ par passage d'agent, au maximum |
| Tomber en panne sans le dire | Une panne devient un doute écrit dans le dossier |
| Régresser après un changement de modèle | `bench --gate` recale les agents qui font moins bien que les règles |

Le **permis à points** mesure l'autonomie méritée : 12 points quand la fiabilité prouvée atteint 90 %. Aujourd'hui, une personne valide toujours, même avec 12 points.

## Lancer le projet

Il faut Docker, [uv](https://docs.astral.sh/uv/) et Node 24. `demo` crée 1 800 combattants fictifs.

```sh
uv sync && npm ci --prefix web
uv run rzcr env                 # secrets au hasard dans .env
docker compose up -d --wait
uv run rzcr migrate
uv run rzcr demo
uv run rzcr bench --seed 1      # les règles jouent seules tant qu'aucun modèle n'est réglé
```

### Ajouter les agents, gratuitement

Installe [Ollama](https://ollama.com), puis :

```sh
ollama pull qwen3.5:9b          # 6,6 Go, tient dans une carte graphique de 8 Go ou plus
```

Ajoute à `.env` :

```sh
INVESTIGATOR_MODEL=ollama_chat/qwen3.5:9b
CONTRADICTOR_MODEL=ollama_chat/qwen3.5:9b
LLM_REASONING=none
LLM_CONCURRENCY=1
```

Relance `uv run rzcr bench --seed 1`. N'importe quel modèle en ligne marche aussi, avec sa clé : voir [`.env.example`](.env.example).

### Ouvrir l'interface

Dans deux terminaux, puis http://localhost:5180 :

```sh
uv run rzcr api
```

```sh
npm run dev --prefix web
```

## Les commandes

| Commande | Effet |
|---|---|
| `rzcr bench --seed 1` | Une partie : 20 sabotages, 20 pièges, un score |
| `rzcr bench --adapt` | La revanche : le saboteur insiste là où il est passé |
| `rzcr bench --gate` | Échoue si les agents font moins bien que les règles |
| `rzcr watch` | Cherche les vraies contradictions, sans saboteur |
| `rzcr guard` | Monte la garde en direct |
| `rzcr strike` | Un coup de saboteur pendant la garde, chronométré |
| `rzcr exam` | Repasse les dossiers déjà tranchés par une personne |
| `rzcr verify` | Contrôle que le journal n'a pas été retouché |
| `rzcr mcp` | Sert les outils en lecture seule à un autre client MCP |

## Sous le capot

```mermaid
flowchart TB
    subgraph web [Interface]
        SV[SvelteKit] --> PR[Prisma, lecture seule]
    end
    subgraph py [Python]
        API[FastAPI] --> LG[LangGraph]
        LG --> AG[Deux agents] --> LL[LiteLLM] --> OL[Ollama<br/>ou un modèle en ligne]
        AG --> MC[Serveur MCP]
    end
    subgraph data [Données]
        PG[(PostgreSQL 17<br/>pgvector)]
        KA[[Kafka]]
    end
    SV --> API
    PR --> PG
    MC --> PG
    LG --> PG
    PG --> KA --> LG
    AG -.-> LF[Langfuse, en option]
```

| Couche | Outils |
|---|---|
| Agents | Python 3.13, LangGraph, LiteLLM, MCP, Pydantic |
| Modèle | Qwen3.5 9B avec Ollama, ou tout autre modèle connu de LiteLLM |
| Données | PostgreSQL 17, pgvector, Prisma, Kafka |
| Interface | FastAPI, SvelteKit |
| Mesure | Langfuse, intervalle de Wilson, calibration |
| Qualité | pytest, Hypothesis, Ruff, Pyright, GitHub Actions |

## Les choix, et ce qu'ils coûtent

| Choix | Pourquoi | Le prix |
|---|---|---|
| Des règles sans IA comme adversaires | Sans elles, impossible de dire si l'IA sert à quelque chose | Le score des agents paraît moins flatteur |
| Un doute plutôt qu'une réponse forcée | Une correction fausse abîme la base | Plus de dossiers pour la personne |
| Un contradicteur au lieu d'une relecture | Un agent défend ses propres erreurs | Deux fois plus d'appels |
| Une personne valide toujours | 20 combats ne prouvent pas 90 % de fiabilité | Pas de correction en pleine nuit |
| Une ressemblance calculée sur les preuves | Les mots d'un message ne disent pas qui a raison | Ne sert que pour ce type d'anomalie |
| Des noms masqués | Sinon le modèle récite au lieu d'enquêter | Un import en plus |

## Limites

- Un seul type d'anomalie : le vainqueur d'un combat.
- 20 sabotages, c'est peu. D'où la marge affichée à côté de chaque score.
- Les signalements de visiteurs sont écrits par le saboteur, à partir de phrases types. De vrais visiteurs seraient moins réguliers.
- Le saboteur, les règles et les consignes des agents ont le même auteur. Les agents, eux, ne peuvent pas lire le corrigé.
- La garde surveille la copie de travail, pas encore le site en ligne.

La suite : essayer un modèle plus grand sur le témoin fiable, puis un patrouilleur Playwright qui vérifie que le site affiche bien ce que dit la base.

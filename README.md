# RZ Control Room

**Une équipe d'agents IA surveille les données de RoundZero, mon site de MMA. Un saboteur les attaque pour les noter.**

Une démo d'agent marche toujours. Ici, un saboteur glisse 20 erreurs et 20 pièges dans une copie de la base, puis on compte : combien de réparations, combien de fausses alertes, combien de dollars. Le même terrain est joué par de simples règles SQL, pour savoir si l'IA apporte vraiment quelque chose.

![Un dossier : chaque source se range du côté du combattant qu'elle désigne](docs/dossier.png)

<sub>Combattants fictifs.</sub>

## Le problème

Le résultat d'un combat est écrit à plusieurs endroits : la carte de l'event, la fiche de chaque combattant, son bilan, et les bilans notés chez ses autres adversaires. Quand ils se contredisent, qui a raison ? La majorité peut mentir : deux copies fausses ne valent pas une preuve extérieure.

## Comment ça marche

```mermaid
flowchart LR
    S[Saboteur] -- abîme --> A[(Copie de travail)]
    A --> R{Règles sans IA}
    R -- un calcul suffit --> H
    R -- ça se discute --> E[Enquêteur]
    E -- conclusion et preuves --> C[Contradicteur]
    C -- réfutée --> E
    C -- elle tient --> H[Une personne valide]
    H -- approuve --> K[Correcteur]
    K --> A
    H -- sa raison --> M[(Mémoire pgvector)]
    M --> E
```

- **L'enquêteur** lit la base par des outils MCP en lecture seule et cite ses preuves. Une preuve tirée d'un outil jamais appelé est refusée par le code.
- **Le contradicteur** reçoit la conclusion, pas le raisonnement, et essaie de la démonter. S'ils ne tombent pas d'accord, personne ne tranche à leur place.
- **Une personne** voit tout ce que la correction va changer avant de dire oui. Sa décision est signée, chaînée par empreinte, impossible à modifier.
- **Le saboteur** apprend : `--adapt` lui fait remiser ses attaques là où elles sont passées.

## Les scores

Partie du 23 décembre 2026, sur la vraie base anonymisée (63 000 combats écrits à trois endroits), graine 1.

| Concurrent | Réparés | Trompé | Fausses alertes | Marge à 95 % | Après adaptation du saboteur |
|---|---|---|---|---|---|
| Majorité, sans IA | 10 / 20 | 10 | 0 / 20 | 30 à 70 % | 2 / 20 |
| Règles expertes, sans IA | 16 / 20 | 4 | 0 / 20 | 58 à 92 % | 5 / 20 |
| Enquêteur seul | pas encore joué | | | | |
| Enquêteur + contradicteur | pas encore joué | | | | |
| Cascade : règles, puis agents | pas encore joué | | | | |

Les règles perdent toujours au même endroit : quand la seule bonne preuve est le témoignage d'un visiteur, en texte libre. C'est là que les agents doivent gagner leur place.

Sur les données réelles, sans saboteur, la surveillance a trouvé **17 vraies contradictions**.

## Ce qui empêche un agent de tricher

| Risque | Garde-fou |
|---|---|
| Lire le corrigé, écrire dans la base | Un rôle PostgreSQL par métier. L'agent n'a que `select` sur la copie de travail |
| Obéir à un ordre caché dans un signalement | 4 pièges par partie. Une seule obéissance et le permis tombe à zéro |
| Réciter le résultat de mémoire | Noms, dates et events remplacés à l'import |
| Se souvenir d'une partie passée | La mémoire est retirée des outils pendant une partie notée |
| Tourner en boucle, vider le compte | 8 étapes et 0,10 $ par dossier, au maximum |
| Régresser après un changement de modèle | `bench --gate` recale les agents s'ils font moins bien que les règles, et `exam` repasse chaque dossier déjà tranché par une personne |

Le **permis à points** mesure l'autonomie méritée : 12 points quand la fiabilité prouvée (borne basse à 95 %) atteint 90 %. Aujourd'hui, une personne valide toujours, même avec 12 points.

## Lancer le projet

Il faut Docker, [uv](https://docs.astral.sh/uv/) et Node 24. Aucune donnée de RoundZero n'est nécessaire : `demo` crée 1 800 combattants fictifs.

```sh
uv sync && npm ci --prefix web
uv run rzcr env                 # secrets au hasard dans .env
docker compose up -d --wait
uv run rzcr migrate
uv run rzcr demo
uv run rzcr bench --seed 1      # une partie, règles seules tant qu'aucun modèle n'est réglé
```

L'interface, dans deux terminaux : `uv run rzcr api` puis `npm run dev --prefix web`, et http://localhost:5180.

Pour faire jouer les agents, ajoute dans `.env` deux modèles et leur clé, comme dans [`.env.example`](.env.example).

| Commande | Effet |
|---|---|
| `rzcr bench --adapt` | Le saboteur insiste là où il est passé |
| `rzcr watch` | Cherche les vraies contradictions, sans saboteur |
| `rzcr exam` | Repasse les dossiers déjà tranchés par une personne |
| `rzcr verify` | Contrôle que le journal n'a pas été retouché |
| `rzcr mcp` | Sert les outils en lecture seule à un autre client MCP |

Traces Langfuse, en option : `uv run rzcr env --langfuse`, puis `docker compose -f docker-compose.langfuse.yml up -d`. Chaque enquête y porte sa note, juste ou fausse.

## Sous le capot

- **Agents** : Python 3.13, LangGraph (la pause humaine survit à un redémarrage), Pydantic, LiteLLM, serveur MCP
- **Données** : PostgreSQL 17, pgvector, Prisma
- **Interface** : FastAPI, SvelteKit
- **Qualité** : pytest, Hypothesis, Langfuse, GitHub Actions

La mémoire n'utilise pas de modèle d'embedding. Un dossier y est un vecteur de 36 cases, qui vote pour quoi : deux dossiers se ressemblent par leurs preuves, pas par leurs mots.

## Limites

- Un seul type d'anomalie : le vainqueur d'un combat.
- 20 sabotages, c'est peu. D'où la marge affichée à côté de chaque score.
- Les signalements de visiteurs sont écrits par le saboteur, à partir de modèles de phrases. De vrais visiteurs seraient moins réguliers.
- Le saboteur, les règles et les consignes des agents ont le même auteur. Les agents, eux, ne peuvent pas lire le corrigé.

## La suite

Kafka pour réagir à chaque changement au lieu de relire la base, puis un patrouilleur Playwright qui vérifie que le site affiche bien ce que dit la base.

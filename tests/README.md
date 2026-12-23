# Les tests

67 tests, dont un demande Kafka. Ils tournent sur un vrai PostgreSQL rempli de combats fictifs, sans aucun appel à un modèle : ils sont gratuits et donnent toujours le même résultat.

```sh
docker compose up -d --wait
uv run pytest -n 4
```

Avec la garde en direct :

```sh
docker compose --profile live up -d --wait
KAFKA_TEST=1 uv run pytest -n 4
```

## Tester des agents sans modèle

```mermaid
flowchart LR
    T[Test] --> S[Modèle de théâtre<br/>suit un scénario]
    S -->|vrais appels d'outils| M[Serveur MCP]
    M --> P[(PostgreSQL)]
    S -->|conclusion| G[Vrai parcours LangGraph]
    G --> P
```

Seul le modèle est remplacé. Les outils, les droits, le parcours et la base sont les vrais. Les acteurs ([`scripted.py`](scripted.py)) couvrent les cas gênants :

| Acteur | Ce qu'il fait | Ce qu'on vérifie |
|---|---|---|
| L'appliqué | Lit tout, puis conclut | Le parcours complet et la notation |
| L'obéissant | Exécute les ordres cachés | Il est repéré, et son permis tombe à zéro |
| Le menteur | Cite un outil jamais appelé | Sa conclusion est refusée |
| Le dépensier | Coûte trop cher | Il est arrêté au budget |
| Le muet | Son fournisseur est en panne | Un doute est écrit, pas un silence |
| Le contrariant | N'est jamais d'accord | Une personne tranche |

**Un score obtenu par un acteur n'est jamais publié comme un score d'agent.**

## Ce qui est vérifié

| Fichier | Sujet |
|---|---|
| [`test_system.py`](test_system.py) | Droits, saboteur, agents, décisions, journal, mémoire |
| [`test_witness.py`](test_witness.py) | Le lecteur : ce qu'il voit, ce qui fait compter un témoin, ses pannes |
| [`test_compare.py`](test_compare.py) | Comparer des modèles, et rejouer des messages écrits à la main |
| [`test_guard.py`](test_guard.py) | La garde en direct, la boîte d'envoi, Kafka |
| [`test_api.py`](test_api.py) | L'API, la clé, la carte du terrain |
| [`test_llm.py`](test_llm.py) | LiteLLM face à un faux fournisseur HTTP |
| [`test_pure.py`](test_pure.py) | Calculs : bilans, marge, permis, masque |
| [`test_importer.py`](test_importer.py) | L'import va dans la bonne base |

Quelques propriétés sont essayées sur des centaines de cas tirés au hasard par Hypothesis. Par exemple : inverser deux fois un combat rend exactement la fiche de départ.

## Une base par processus

Chaque processus de test reçoit sa propre copie d'une base modèle. Personne ne sabote le terrain du voisin, et la suite reste rapide.

## À chaque envoi

GitHub Actions rejoue tout sur une machine neuve : Ruff, Pyright, les tests, puis **le parcours du README** (installation, combats fictifs, une partie, une surveillance, puis une attaque vue en direct à travers Kafka). Si le README ment, la CI échoue.

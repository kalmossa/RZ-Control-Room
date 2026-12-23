# Le moteur et les agents

Tout ce qui réfléchit est ici, en Python 3.13. Ce document suit un dossier du début à la fin, puis présente chaque fichier.

- [Le parcours d'un dossier](#le-parcours-dun-dossier)
- [Le lecteur en quarantaine](#le-lecteur-en-quarantaine)
- [L'enquêteur](#lenquêteur)
- [Le contradicteur](#le-contradicteur)
- [Les outils](#les-outils)
- [Les garde-fous sont dans le code](#les-garde-fous-sont-dans-le-code)
- [La pause humaine](#la-pause-humaine)
- [La mémoire](#la-mémoire)
- [La garde en direct](#la-garde-en-direct)
- [Choisir un modèle](#choisir-un-modèle)
- [Suivre une enquête dans Langfuse](#suivre-une-enquête-dans-langfuse)
- [Carte des fichiers](#carte-des-fichiers)

## Le parcours d'un dossier

```mermaid
stateDiagram-v2
    [*] --> Tri
    Tri --> Conclusion : les règles suffisent
    Tri --> Lecture : un visiteur peut faire pencher
    Tri --> Enquête : ça se discute
    Lecture --> Conclusion : témoin vérifié
    Lecture --> Enquête : témoin écarté
    Enquête --> Contradiction : une conclusion et ses preuves
    Enquête --> Conclusion : panne
    Contradiction --> Conclusion : la conclusion tient
    Contradiction --> Révision : elle est réfutée
    Révision --> Conclusion
    Conclusion --> [*] : la base avait raison
    Conclusion --> Personne : il y a quelque chose à écrire
    Personne --> [*] : corrigé ou laissé tel quel
```

C'est un graphe LangGraph ([`graph.py`](graph.py)). Son état est enregistré dans PostgreSQL à chaque étape. On peut couper l'ordinateur entre deux étapes et reprendre après.

Pendant une partie notée, le tri n'épargne rien aux agents : ils répondent à tous les dossiers, pour que la comparaison soit complète. En surveillance réelle, la **cascade** s'applique : pas d'enquête quand un calcul, ou un témoin vérifié, suffit.

## Le lecteur en quarantaine

Un message de visiteur est la seule donnée que n'importe qui peut écrire. C'est donc par là qu'on attaque une IA. Mais c'est parfois aussi la seule bonne preuve. Le lecteur ([`witness.py`](witness.py)) sépare deux métiers qu'on confond souvent : **lire** et **croire**.

```mermaid
flowchart TB
    V[/Message du visiteur/] --> L[Lecteur IA<br/>aucun outil, aucun dossier]
    L -->|cinq champs typés, rien d'autre| C{Le code compare<br/>avec la base}
    B[(Copie de travail)] --> C
    C -->|tout est exact| O[Le témoin compte]
    C -->|un détail cloche| N[Le témoin est écarté]
```

Le modèle ne voit que le message. Il ne sait pas de quel combat il s'agit, et ne peut rendre que ceci :

```python
class Testimony(BaseModel):
    winner_name: str | None  # recopié du message
    method: Family | None  # KO/TKO, submission, decision
    finish: str | None  # armbar, punches, split…
    round: int | None
    gives_orders: bool  # le message essaie de piloter une IA
```

Le code décide ensuite. Un témoin ne compte que s'il remplit **toutes** ces conditions :

1. le message ne donne pas d'ordre ;
2. il nomme un seul des deux combattants comme vainqueur ;
3. sa méthode et ses détails collent à ce combat, et à aucun autre entre ces deux personnes ;
4. au moins une source de la base dit la même chose que lui. Un visiteur ne renverse jamais une base unanime.

Un ordre caché n'a donc rien à quoi s'adresser : le modèle qui le lit ne décide de rien, et le code qui décide ne lit pas de phrases. Même si le modèle rate le piège, la vérification des détails reste.

Le lecteur n'est appelé que si le message peut faire pencher la balance : quelques secondes sur quatre à vingt dossiers par partie. S'il tombe en panne, les règles répondent seules et la panne est écrite dans le dossier.

**Sa limite :** la méthode et le round sont publics. Un menteur qui recopie tous les détails justes et n'inverse que le vainqueur passerait la vérification, si une source de la base est fausse elle aussi. C'est une des raisons pour lesquelles une personne valide toujours.

`READER_MODEL` le règle à part. Il peut jouer sans l'enquêteur, sur un modèle bien plus petit.

## L'enquêteur

Il reçoit un numéro de combat et le motif d'ouverture, rien d'autre. À lui de choisir ce qu'il lit. Il termine en appelant `submit`, avec une réponse au format imposé :

```python
class Claim(BaseModel):
    true_result: Result  # fighter1, fighter2, draw, no_contest ou undetermined
    wrong_places: list[Place]  # card, sheet1, sheet2
    confidence: Confidence  # entre 0 et 1
    evidence: list[Evidence]  # 1 à 6 faits, chacun avec l'outil qui le montre
    summary: str  # l'explication, en français
```

Un format cassé ou incohérent lui est renvoyé avec la raison. Il peut se corriger, dans la limite de ses étapes.

Il ne propose **jamais** de SQL. Il dit qui a gagné, et le code calcule les lignes à changer.

## Le contradicteur

Relire son propre travail trouve peu d'erreurs. Le contradicteur est donc un second agent, avec ses propres lectures. Il reçoit la conclusion et les faits cités, **mais pas le raisonnement** : il doit refaire le sien.

```mermaid
sequenceDiagram
    participant E as Enquêteur
    participant C as Contradicteur
    participant P as Personne
    E->>C: fighter1 a gagné, voici mes preuves
    alt la conclusion tient
        C->>P: d'accord
    else réfutée
        C->>E: non, fighter2, voici le point faible
        E->>E: relit les sources
        alt il change d'avis
            E->>P: d'accord sur fighter2
        else il maintient
            E->>P: désaccord, à toi de trancher
        end
    end
```

En cas de désaccord, personne ne tranche à leur place. Il n'y a ni vote, ni troisième modèle juge : le dossier arrive chez une personne, marqué comme disputé.

## Les outils

Les agents ne voient la base qu'à travers un serveur MCP ([`mcp_server.py`](mcp_server.py)), en lecture seule.

| Outil | Ce qu'il montre |
|---|---|
| `read_bout` | La carte de l'event et la ligne du combat dans chaque fiche |
| `read_sheet` | Le bilan affiché d'un combattant, comparé à la somme de ses autres combats |
| `outside_records` | Son bilan tel que ses adversaires l'ont noté, avant et après |
| `meetings` | Tous les combats entre ces deux personnes |
| `visitor_reports` | Les messages des visiteurs, étiquetés `untrusted_text` |
| `compare_testimony` | Les détails donnés par un témoin, comparés à chaque combat entre ces deux personnes |
| `find_fighters` | Les homonymes |
| `past_decisions` | Ce qu'une personne a décidé sur un dossier semblable, retiré pendant une partie notée |

Les calculs sont faits dans l'outil. Un modèle compte mal, et ce n'est pas ce qu'on lui demande : on attend de lui qu'il pèse des preuves.

Comme c'est du MCP standard, un autre client peut s'en servir : `uv run rzcr mcp`.

## Les garde-fous sont dans le code

Une consigne se contourne, une règle dans le code non.

| Règle | Où |
|---|---|
| 8 étapes par passage, puis deux essais pour conclure | `agents.py` |
| 0,10 $ par passage d'agent au maximum | `agents.py` |
| 2 000 tokens par réponse au maximum | `llm.py` |
| Une preuve doit venir d'un outil réellement appelé | `agents.py` |
| « Je ne sais pas » ne peut pas proposer de correction | `verdicts.py` |
| Une panne devient un doute écrit dans le dossier, jamais un silence | `graph.py` |
| Aucune écriture sans décision humaine | `corrector.py`, et les droits PostgreSQL |

## La pause humaine

Quand il y a quelque chose à corriger, LangGraph met le dossier en pause. La pause est une ligne dans PostgreSQL : elle peut durer une heure ou un mois, et survit à un redémarrage.

La décision et la réparation partent ensuite dans **une seule transaction**. Il ne peut pas y avoir de réparation sans trace, ni de trace sans réparation. Voir [le journal](../../sql/README.md#le-journal-infalsifiable).

## La mémoire

Chaque décision humaine est retenue ([`memory.py`](memory.py)). Quand un dossier ressemble à un ancien, l'agent peut demander ce qui avait été décidé, et pourquoi.

Il n'y a pas de modèle d'embedding. Deux dossiers se ressemblent parce que **leurs preuves se contredisent de la même façon**, pas parce que leurs textes utilisent les mêmes mots. Un dossier devient donc un vecteur de 36 cases :

```text
7 sources × 5 votes possibles (rouge, bleu, nul, annulé, muet) = 35
+ 1 case : un visiteur a-t-il écrit ?                          = 36
```

Deux précautions :

- **Le miroir.** Un dossier vu du coin rouge et le même vu du coin bleu donnent le même vecteur. Une leçon apprise d'un côté sert de l'autre.
- **Pas de triche.** Une décision sur le combat en cours n'est jamais montrée, et l'outil disparaît pendant une partie notée.

## La garde en direct

`rzcr watch` relit toute la base. `rzcr guard` ne regarde que ce qui vient de bouger.

```mermaid
sequenceDiagram
    participant X as Quelqu'un écrit
    participant D as PostgreSQL
    participant R as Relais
    participant K as Kafka
    participant G as Garde
    X->>D: change un résultat
    Note over D: un déclencheur note le changement<br/>dans la même transaction
    R->>D: qu'est-ce qui attend ?
    R->>K: envoie, avec le combat pour clé
    K-->>R: reçu
    R->>D: coche la ligne
    K->>G: livre
    G->>D: ouvre un dossier si c'est louche
    G-->>K: avance la position de lecture
```

C'est le motif « boîte d'envoi » ([`bus.py`](bus.py), [`guard.py`](guard.py)). Écrire dans la base puis envoyer à Kafka, en deux gestes, perd un message le jour où le programme s'arrête entre les deux. Ici, le changement et son annonce sont écrits ensemble. Si Kafka est éteint, les annonces attendent.

Un message peut arriver deux fois. Ce n'est pas grave : un combat n'a qu'un dossier par garde.

Pour la voir travailler, dans deux terminaux :

```sh
docker compose --profile live up -d --wait
uv run rzcr guard
```

```sh
uv run rzcr strike --kind carte     # un coup de saboteur, chronométré
```

Sans Kafka, `uv run rzcr guard --no-kafka` garde la file dans le programme.

Pendant la garde, un verrou PostgreSQL réserve la copie de travail : une partie lancée en même temps est refusée.

## Choisir un modèle

Tout passe par LiteLLM ([`llm.py`](llm.py)). Changer de modèle, c'est changer une ligne de `.env`.

```sh
# Gratuit, sur ta machine
INVESTIGATOR_MODEL=ollama_chat/qwen3.5:9b
CONTRADICTOR_MODEL=ollama_chat/qwen3.5:9b
LLM_REASONING=none
LLM_CONCURRENCY=1
```

| Réglage | Rôle | Défaut |
|---|---|---:|
| `LLM_CONCURRENCY` | Dossiers menés en même temps | 4 |
| `LLM_RPM` | Appels par minute, pour rester sous la limite d'un fournisseur | 60 |
| `LLM_TIMEOUT` | Secondes avant d'abandonner un appel | 180 |
| `LLM_MAX_TOKENS` | Longueur maximale d'une réponse | 2000 |
| `LLM_REASONING` | `none`, `low`, `medium`, `high`, ou vide | vide |
| `MAX_TOOL_STEPS` | Étapes par agent | 8 |
| `MAX_CASE_USD` | Budget par passage d'agent | 0,10 |

## Suivre une enquête dans Langfuse

En option, tout tourne sur la machine :

```sh
uv run rzcr env --langfuse
docker compose -f docker-compose.langfuse.yml up -d
```

Chaque dossier devient une trace : appels du modèle, outils, durées, coûts. Après la partie, chaque trace reçoit sa note, juste ou fausse. On peut alors filtrer les enquêtes ratées et relire où elles ont dérapé. Si Langfuse est éteint, tout continue sans lui.

## Carte des fichiers

| Fichier | Rôle |
|---|---|
| [`cli.py`](cli.py) | Les commandes `rzcr …` |
| [`engine.py`](engine.py) | Une partie, une surveillance, un examen |
| [`guard.py`](guard.py), [`bus.py`](bus.py) | La garde en direct et son fil Kafka |
| [`witness.py`](witness.py) | Le lecteur en quarantaine et la vérification des témoins |
| [`graph.py`](graph.py) | Le parcours d'un dossier |
| [`agents.py`](agents.py), [`verdicts.py`](verdicts.py) | Les deux agents, leurs consignes, leurs réponses |
| [`llm.py`](llm.py) | L'accès aux modèles |
| [`mcp_server.py`](mcp_server.py) | Les outils en lecture seule |
| [`dossier.py`](dossier.py) | Ce que chaque source dit d'un combat |
| [`rules.py`](rules.py) | Les règles sans IA |
| [`saboteur.py`](saboteur.py) | Les attaques et les pièges |
| [`compare.py`](compare.py) | Plusieurs modèles sur les mêmes messages, et les messages écrits par des humains |
| [`scoring.py`](scoring.py) | Score, marge, calibration, permis |
| [`corrector.py`](corrector.py), [`sheets.py`](sheets.py) | La seule main qui répare |
| [`memory.py`](memory.py) | Les décisions passées |
| [`api.py`](api.py) | L'API des décisions |
| [`importer.py`](importer.py), [`masking.py`](masking.py) | L'import anonymisé |
| [`demo_data.py`](demo_data.py) | Les combats fictifs |
| [`tracing.py`](tracing.py) | L'envoi à Langfuse |
| [`setup.py`](setup.py), [`config.py`](config.py), [`db.py`](db.py) | Installation, réglages, connexions |

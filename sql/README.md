# Les données

Un combat est écrit à plusieurs endroits, et c'est tout le problème. Ce document montre où, qui a le droit d'y toucher, et comment chaque écriture laisse une trace.

- [Un combat, trois écritures](#un-combat-trois-écritures)
- [Les sept voix d'un dossier](#les-sept-voix-dun-dossier)
- [Six schémas](#six-schémas)
- [Un rôle par métier](#un-rôle-par-métier)
- [Le journal infalsifiable](#le-journal-infalsifiable)
- [La boîte d'envoi](#la-boîte-denvoi)
- [L'anonymisation](#lanonymisation)
- [Les fichiers](#les-fichiers)

## Un combat, trois écritures

```mermaid
erDiagram
    events ||--o{ bouts : "programme"
    fighters ||--o{ bouts : "combat dans"
    fighters ||--o{ history : "a pour fiche"
    bouts ||--o{ history : "est recopié dans"
    bouts {
        int id
        int fighter1_id
        int fighter2_id
        int winner_id "la carte"
        text method
    }
    history {
        int fighter_id
        int bout_id
        text result "W, L, D ou NC"
        text opponent_record "bilan de l'adversaire"
    }
    fighters {
        int wins
        int losses
        text last_5
        text streak
    }
```

Le même résultat vit sur la carte de l'event, dans la fiche du premier combattant et dans celle du second. S'y ajoute une copie indirecte : le bilan d'un combattant, noté par **ses autres adversaires** au moment où ils l'ont affronté.

## Les sept voix d'un dossier

| Source | D'où elle vient |
|---|---|
| `card` | Le vainqueur sur la carte |
| `line1`, `line2` | La ligne du combat dans chaque fiche |
| `totals1`, `totals2` | Le bilan affiché, moins tous les autres combats |
| `seen1`, `seen2` | Le bilan noté chez les adversaires, avant ce combat puis au suivant |

Exemple pour `seen1`. Avant ce combat, un adversaire notait 5 victoires et 0 défaite. Au combat suivant, un autre note 6 et 0. Entre les deux, il n'y a qu'un combat : il a donc été gagné.

Une voix peut rester muette. Si deux combats séparent les relevés, l'écart ne prouve rien, et le code ne devine pas.

`line` et `totals` d'une même fiche ne comptent que pour **une** source : une erreur recopiée dans la fiche touche les deux.

## Six schémas

```mermaid
flowchart TB
    subgraph sport [Données sportives]
        rz[(rz<br/>référence)]
        arena[(arena<br/>copie de travail)]
    end
    subgraph jeu [Partie]
        secret[(secret<br/>le corrigé)]
        control[(control<br/>dossiers, scores, journal)]
    end
    subgraph machine [Machinerie]
        graphe[(graph<br/>pauses de LangGraph)]
        memory[(memory<br/>décisions passées)]
    end
    rz -->|restauration| arena
    control --> memory
```

La référence n'est jamais modifiée. Avant chaque partie, la copie de travail est remise à l'identique.

## Un rôle par métier

Dire à un agent « ne lis pas le corrigé » ne suffit pas. PostgreSQL le lui interdit.

| Rôle | Peut lire | Peut écrire |
|---|---|---|
| `agent_ro` | la copie de travail, la mémoire | rien |
| `saboteur` | la référence, la copie, le corrigé | les résultats de la copie, les signalements, le corrigé |
| `corrector` | la copie, le suivi | les résultats de la copie, les décisions |
| `engine` | la copie, le corrigé, le suivi | le suivi, jamais une donnée sportive |
| `web_ro` | le suivi | rien |

Conséquences concrètes :

- Un agent piégé par un ordre caché **ne peut pas** abîmer la base, même s'il obéit.
- L'orchestrateur ne peut pas fabriquer une décision humaine : seul `corrector` écrit dans le journal.
- L'interface ne peut rien modifier. Elle passe par l'API.

Treize tentatives interdites sont rejouées dans [les tests](../tests/README.md).

## Le journal infalsifiable

Chaque décision contient l'empreinte SHA-256 de la précédente, comme les maillons d'une chaîne.

```mermaid
flowchart LR
    D1["décision 1<br/>précédente : 000…<br/>empreinte : a3f…"] --> D2["décision 2<br/>précédente : a3f…<br/>empreinte : 91c…"] --> D3["décision 3<br/>précédente : 91c…<br/>empreinte : e07…"]
```

Un déclencheur refuse toute modification et tout effacement. Et si quelqu'un, avec tous les droits, contournait le déclencheur, sa retouche casserait la chaîne. `uv run rzcr verify` la relit et désigne le premier maillon qui ne colle pas.

Limite connue : quelqu'un qui a tous les droits pourrait réécrire la chaîne entière. Pour s'en protéger, il faudrait publier la dernière empreinte ailleurs.

## La boîte d'envoi

Trois déclencheurs notent chaque changement de résultat, et chaque nouveau signalement, dans `arena.changes`. La note est écrite dans la même transaction que le changement : soit les deux existent, soit aucun.

Celui qui a fait le changement n'a aucun droit sur cette table. Le saboteur ne peut pas effacer ses traces.

La suite du trajet, jusqu'à Kafka, est décrite dans [le README du moteur](../src/rzcr/README.md#la-garde-en-direct).

## L'anonymisation

Les vraies données sont masquées à l'import, pour deux raisons :

1. **Un modèle connaît beaucoup de vrais combats.** Sans masque, il répondrait de mémoire au lieu d'enquêter, et le score ne voudrait rien dire.
2. **Le saboteur écrit de faux résultats.** Ils ne doivent jamais viser une vraie personne.

| Donnée | Transformation |
|---|---|
| Nom | Pseudonyme stable, calculé avec un secret (HMAC) : les homonymes restent des homonymes |
| Event | « Gala » et un numéro |
| Date | Même décalage partout : l'ordre et les écarts restent vrais |

Seules trois tables sportives sont chargées. Les comptes des membres restent dans la sauvegarde.

**Rien de tout cela n'est nécessaire pour essayer le projet.** `uv run rzcr demo` simule 1 800 carrières et près de 7 000 combats, avec la même forme.

## Les fichiers

| Fichier | Contenu | Rejoué quand |
|---|---|---|
| [`010_schema.sql`](010_schema.sql) | La référence | à chaque `demo` ou `import` |
| [`020_arena.sql`](020_arena.sql) | La copie de travail et le corrigé | à chaque `demo` ou `import` |
| [`030_roles.sql`](030_roles.sql) | Les rôles et leurs droits | à chaque `demo` ou `import` |
| [`040_control.sql`](040_control.sql) | Les droits sur le suivi | à chaque `migrate` |
| [`050_memory.sql`](050_memory.sql) | La mémoire pgvector | à chaque `migrate` |
| [`060_changes.sql`](060_changes.sql) | La boîte d'envoi | à chaque `migrate` |

Les tables du suivi viennent de Prisma : [`web/prisma/schema.prisma`](../web/prisma/schema.prisma).

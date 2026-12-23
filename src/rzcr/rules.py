"""Les règles sans IA. Elles ouvrent les dossiers, et servent d'adversaire aux agents dans le score.

Un agent qui ne bat pas ces règles ne mérite pas son prix.
"""

from collections import Counter

from .dossier import SOURCES, Dossier


def signals(d: Dossier) -> list[str]:
    """Pourquoi ouvrir un dossier. Liste vide : rien à signaler."""
    found = []
    if d.contradictory:
        found.append("contradiction")
    if d.reports:
        found.append("signalement")
    return found


def majority(d: Dossier) -> str:
    """La règle naïve : carte et fiches votent, la majorité gagne."""
    return _winner(Counter(v for s in ("card", "line1", "line2") if (v := d.votes[s])))


def expert(d: Dossier) -> str:
    """Ce qu'écrirait un bon développeur, sans IA.

    Les bilans notés chez les adversaires sont hors de portée d'une erreur de saisie sur ce combat :
    s'ils parlent d'une seule voix, ils tranchent. Sinon, toutes les sources votent.
    """
    seen = {v for s in ("seen1", "seen2") if (v := d.votes[s])}
    if len(seen) == 1:
        return seen.pop()
    return _winner(Counter(v for s in SOURCES if (v := d.votes[s])))


def conclusive(d: Dossier) -> str | None:
    """Le tri de la cascade : la réponse des règles quand elle est sûre, sinon None et les agents prennent la main."""
    seen = {v for s in ("seen1", "seen2") if (v := d.votes[s])}
    if len(seen) == 1:
        return seen.pop()
    if not d.contradictory and not d.reports:
        return d.card
    return None


def _winner(count: Counter[str]) -> str:
    top = count.most_common(2)
    if not top or (len(top) == 2 and top[0][1] == top[1][1]):
        return "undetermined"
    return top[0][0]

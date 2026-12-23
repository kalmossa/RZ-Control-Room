"""Ce qui se déduit d'une suite de résultats. Fonctions pures, partagées par l'import, le saboteur et le correcteur."""

from collections import Counter
from collections.abc import Sequence
from typing import TypedDict

RESULTS = ("W", "L", "D", "NC")
FLIP = {"W": "L", "L": "W", "D": "D", "NC": "NC"}


class Totals(TypedDict):
    wins: int
    losses: int
    draws: int
    no_contests: int
    last_5: str
    streak: str


def totals(results: Sequence[str]) -> Totals:
    """`results` va du plus ancien au plus récent."""
    count = Counter(results)
    run = 0
    for r in reversed(results):
        if r != results[-1]:
            break
        run += 1
    return Totals(
        wins=count["W"],
        losses=count["L"],
        draws=count["D"],
        no_contests=count["NC"],
        last_5=",".join(results[-5:]),
        streak=f"{run}{results[-1]}" if results else "",
    )

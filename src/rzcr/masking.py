"""Anonymisation à l'import.

Deux raisons. Un modèle connaît beaucoup de vrais combats : sans masque, il répondrait de mémoire au lieu
d'enquêter, et le score ne voudrait rien dire. Et le saboteur écrit de faux résultats : ils ne doivent
jamais viser une vraie personne.

Le même nom donne toujours le même pseudonyme, donc les liens et les homonymes sont conservés.
"""

import hashlib
import hmac
import unicodedata

FIRST = (
    "Adan Aldo Alek Amaro Anton Arlo Armen Arvid Aslan Axel Bako Bastien Beno Boris Bram Caio Casimir Cedro Ciro "
    "Corin Dago Damir Danilo Dario Davor Denko Diego Dorian Edgar Egon Elio Emil Enzo Erik Ezio Fabio Farid Felix "
    "Filip Florin Gael Gaspar Goran Gustav Hakan Hamid Hugo Ibai Igor Ilan Imran Isak Ivo Jalen Janko Jarek Joao "
    "Jonas Jorn Kaito Kamil Karim Kasper Kenji Kiril Kofi Lamar Lars Leandro Levan Lior Luca Lucio Malik Marek "
    "Marius Mateo Mikel Milan Mirko Nabil Nando Nestor Niko Nils Odin Olek Omar Orest Oskar Otis Pavel Petar Rafa "
    "Ramon Rashid Remo Ruben Rustam Sacha Salim Samir Sandro Selim Sergi Simon Stefan Sven Tariq Teo Tibor Timur "
    "Tomas Uros Valon Vasco Viktor Vito Wim Yago Yanis Yusuf Zaid Zeno Zoran"
).split()
HEAD = (
    "Ada Alma Andra Arda Bala Bara Beli Berga Bori Brana Cala Cande Cara Casta Corda Dala Dara Dela Dorna Drago Duma "
    "Elba Era Esta Fala Fara Fena Gala Gara Gori Grana Hala Hara Hola Ila Isa Jara Jela Kala Kara Kova Kora Lama Lara "
    "Leva Lora Mala Mara Meri Mora Nara Neva Nora Ola Ora Osta Pala Para Pera Pola Rada Rava Reza Rola Sala Sara Seva "
    "Sola Stana Sura Tala Tara Teva Tora Ula Una Vala Vara Vela Vora Wala Wara Yala Yara Zala Zara Zela Zora"
).split()
TAIL = (
    "bek berg bic dar dez din dov dze gan gard gin gov grin han hart ji kan kin kov lan lev lin man mir mont nev nik "
    "nov ques ran rek res rez ric rin rov san sen shi sic ski son sov tan tch tez thal tin tov van vic vik vin von "
    "wa wald wen xo yan yev zade zan zic zin"
).split()
INITIALS = "ABCDEFGHIJKLMNOPRSTVWYZ"


def normalize(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().split()) or name


def _digest(secret: str, kind: str, value: str) -> int:
    return int.from_bytes(hmac.new(secret.encode(), f"{kind}:{value}".encode(), hashlib.sha256).digest()[:12])


def fake_name(secret: str, name: str) -> str:
    n = _digest(secret, "name", normalize(name))
    n, a = divmod(n, len(FIRST))
    n, b = divmod(n, len(INITIALS))
    n, c = divmod(n, len(HEAD))
    n, d = divmod(n, len(TAIL))
    return f"{FIRST[a]} {INITIALS[b]}. {HEAD[c]}{TAIL[d]}"


def fake_event(secret: str, name: str) -> str:
    return f"Gala {_digest(secret, 'event', normalize(name)) % 90_000 + 10_000}"


def date_shift(secret: str) -> int:
    """Décalage en jours, le même partout : l'ordre et les écarts entre combats restent vrais."""
    return -(400 + _digest(secret, "date", "shift") % 1500)

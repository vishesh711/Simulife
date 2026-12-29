"""
How fast a life goes by.

The valley's own year has 360 days, but people grow a year older every 30 days. Otherwise
nobody watching would ever see a child of the village grow up, or its parents grow old.
Everything that depends on age counts in years of life and takes its pace from here.
"""

import math
from typing import Dict, List

DAYS_PER_YEAR = 30
NINE_MONTHS = round(0.75 * DAYS_PER_YEAR)
GROWN_UP = 16
CHILDREN_UNTIL = 45  # the oldest age at which a woman can become pregnant

# Children learn these names. Nobody is named after somebody who has lived here before.
NAMES: Dict[str, List[str]] = {
    "male": (
        "Aiden Alden Anselm Arlen Bastian Bor Caleb Corin Dagan Doran Edric Eamon Ethan Farin Fenn Finn Gabriel Garan "
        "Gareth Halden Ivo Isaac Jasper Joss Kelan Keir Lorcan Levin Liam Magnus Milo Miles Noah Nevin Oren Owen Perrin "
        "Quill Ragnar Ronan Sander Soren Tarn Theo Torin Ulric Varin Willem Yorick"
    ).split(),
    "female": (
        "Alma Anwen Aria Astrid Blythe Brenna Briar Clara Ciara Dalia Della Eden Elin Esme Fiona Freya Fern Grace Greta "
        "Hazel Hilda Imara Ingrid Iris Juna Kaia Kira Leona Liv Luna Maya Mira Mabel Nora Neve Olive Odette Pia Quinn "
        "Rhea Rosa Saskia Signe Thea Tilda Una Vera Willa Ysolde"
    ).split(),
}
BEGINNINGS = "Al Ar Bel Bran Cal Dar Dor El Fal Gal Hal Il Jor Kal Kel Lor Mal Mar Mel Nal Ner Or Ral Ren Sal Sel Tal Tor Val Wil".split()
ENDINGS = {
    "male": "an ar en ic in o or ric ros us win".split(),
    "female": "a ana ela ena eth ia ina ira issa ora wen".split(),
}


def age_on(day: int, birth_day: int) -> int:
    return (day - birth_day) // DAYS_PER_YEAR


def fertility_at(age: int) -> float:
    if age < GROWN_UP:
        return 0.0
    return 1.0 if age <= 35 else max(0.1, 1.0 - 0.07 * (age - 35))


def risk_of_dying(age: int) -> float:
    """In one year of life, for somebody in ordinary health. Nobody lives for ever: it doubles every seven years."""
    early = 0.015 if age < 3 else 0.002
    return early + 0.0009 * math.exp(0.1 * (age - 30))


def names_for(gender: str) -> List[str]:
    """In the order in which they are used up: the known ones first."""
    return NAMES[gender] + [start + end for end in ENDINGS[gender] for start in BEGINNINGS]

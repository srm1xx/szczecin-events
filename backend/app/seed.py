"""Idempotent seed of reference data: categories and well-known Szczecin venues."""

from sqlalchemy.dialects.postgresql import insert

from app.core.db import SessionLocal
from app.models import Category, Venue

CATEGORIES = [
    (
        "koncert",
        "Koncert",
        "Concert",
        "koncert, muzyka na żywo, jazz, rock, muzyka klasyczna, filharmonia; concert, live music",
    ),
    (
        "teatr",
        "Teatr",
        "Theatre",
        "spektakl teatralny, przedstawienie, opera, balet, kabaret; theatre play, performance",
    ),
    (
        "wystawa",
        "Wystawa",
        "Exhibition",
        "wystawa, muzeum, galeria, sztuka, wernisaż; exhibition, museum, art gallery",
    ),
    ("film", "Film", "Film", "seans filmowy, kino, pokaz filmu, festiwal filmowy; film screening, cinema"),
    (
        "sport",
        "Sport",
        "Sport",
        "mecz, zawody sportowe, bieg, turniej, aktywność fizyczna; sports match, race",
    ),
    (
        "edukacja",
        "Edukacja",
        "Education",
        "wykład, warsztaty, szkolenie, konferencja, spotkanie autorskie; lecture, workshop",
    ),
    (
        "dzieci",
        "Dla dzieci",
        "For kids",
        "wydarzenie dla dzieci i rodzin, bajka, warsztaty dla dzieci; family and kids event",
    ),
    (
        "festiwal",
        "Festiwal",
        "Festival",
        "festiwal, święto miasta, jarmark, plener; festival, city fair, open air",
    ),
    (
        "impreza",
        "Impreza",
        "Party",
        "impreza klubowa, dj, potańcówka, życie nocne; club night, party, nightlife",
    ),
    (
        "spotkanie",
        "Spotkanie",
        "Meetup",
        "spotkanie społeczności, meetup, networking, dyskusja; community meetup, networking",
    ),
    ("inne", "Inne", "Other", "inne wydarzenie lokalne; other local event"),
]

VENUES = [
    ("Filharmonia im. Mieczysława Karłowicza", "ul. Małopolska 48"),
    ("Opera na Zamku", "ul. Korsarzy 34"),
    ("Muzeum Narodowe w Szczecinie – Gmach Główny", "ul. Staromłyńska 27"),
    ("Trafostacja Sztuki", "ul. Świętego Ducha 4"),
    ("Teatr Współczesny", "Wały Chrobrego 3"),
    ("Teatr Polski", "ul. Swarożyca 5"),
]


def seed() -> None:
    with SessionLocal.begin() as session:
        session.execute(
            insert(Category)
            .values(
                [
                    {"slug": slug, "name_pl": pl, "name_en": en, "description": desc}
                    for slug, pl, en, desc in CATEGORIES
                ]
            )
            .on_conflict_do_nothing(index_elements=["slug"])
        )
        session.execute(
            insert(Venue)
            .values([{"name": name, "address": address, "city": "Szczecin"} for name, address in VENUES])
            .on_conflict_do_nothing(index_elements=["name"])
        )


if __name__ == "__main__":
    seed()
    print(f"Seeded {len(CATEGORIES)} categories and {len(VENUES)} venues.")

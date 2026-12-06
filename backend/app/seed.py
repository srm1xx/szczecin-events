"""Idempotent seed of reference data: categories, well-known Szczecin venues and scraped sources."""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import Category, Source, User, UserProfile, Venue

ADMIN_EMAIL = "admin@szczecin.events"
ADMIN_PASSWORD = "admin1234"
DEMO_EMAIL = "demo@szczecin.events"
DEMO_PASSWORD = "demo1234"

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
    ("Teatr Kana", "plac św. św. Piotra i Pawła 4"),
    ("Dom Kultury „13 Muz”", "Plac Żołnierza Polskiego 2"),
    ("Galeria Tworzę się", "Plac Żołnierza Polskiego 2"),
    ("Kościół pw. Świętych Piotra i Pawła", "ul. Tadeusza Mazowieckiego 1"),
    ("Teatr Mały", "Deptak Bogusława 6"),
    ("Teatr Lalek Pleciuga", "plac Teatralny 1"),
    ("Zamek Książąt Pomorskich", "ul. Korsarzy 34"),
    ("Kino Pionier 1907", "al. Wojska Polskiego 2"),
    ("Enea Arena", "ul. Władysława Szafera 3/5"),
    ("Netto Arena", "ul. Władysława Szafera 3/5"),
    ("Stadion Miejski im. Floriana Krygiera", "ul. Karłowicza 28"),
    ("Loft Szczecin", "ul. Struga 70"),
]

# (name, base_url, parser_key, crawl_delay_ms) – parser_key must exist in app.scraping.adapters.ADAPTERS
SOURCES = [
    ("Dom Kultury 13 Muz", "https://13muz.eu", "muz13", 2000),
    ("Filharmonia im. Mieczysława Karłowicza", "https://filharmonia.szczecin.pl", "filharmonia", 3000),
    ("Teatr Kana", "https://teatrkana.pl", "teatr_kana", 3000),
    ("Opera na Zamku", "https://opera.szczecin.pl", "opera", 3000),
    ("Teatr Współczesny", "https://wspolczesny.szczecin.pl", "wspolczesny", 3000),
    ("Teatr Lalek Pleciuga", "https://pleciuga.pl", "pleciuga", 3000),
    ("Teatr Polski", "https://teatrpolski.eu", "teatr_polski", 3000),
    ("Trafostacja Sztuki", "https://trafo.art", "trafo", 3000),
    ("Zamek Książąt Pomorskich", "https://zamek.szczecin.pl", "zamek", 3000),
    ("Kino Pionier 1907", "https://pionier1907.pl", "pionier", 3000),
    ("Enea Arena", "https://eneaarena.pl", "enea_arena", 3000),
    ("Muzeum Narodowe w Szczecinie", "https://muzeum.szczecin.pl", "muzeum", 3000),
    ("Miejski Ośrodek Kultury", "https://mok.szczecin.pl", "mok", 3000),
    ("Wydarzenia Szczecin", "https://wydarzenia.szczecin.eu", "wiadomosci", 2000),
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
        venue_insert = insert(Venue).values(
            [{"name": name, "address": address, "city": "Szczecin"} for name, address in VENUES]
        )
        # a venue first created by a scraper has no address; fill it in without overwriting one it has
        session.execute(
            venue_insert.on_conflict_do_update(
                index_elements=["name"],
                set_={"address": func.coalesce(Venue.address, venue_insert.excluded.address)},
            )
        )
        session.execute(
            insert(Source)
            .values(
                [
                    {
                        "name": name,
                        "base_url": url,
                        "parser_key": key,
                        "crawl_delay_ms": delay,
                        "active": True,
                    }
                    for name, url, key, delay in SOURCES
                ]
            )
            .on_conflict_do_nothing(index_elements=["base_url"])
        )
        _ensure_user(
            session,
            email=ADMIN_EMAIL,
            password=ADMIN_PASSWORD,
            display_name="Admin",
            role="admin",
            categories=["koncert", "teatr", "wystawa"],
        )
        _ensure_user(
            session,
            email=DEMO_EMAIL,
            password=DEMO_PASSWORD,
            display_name="Demo",
            role="user",
            categories=["koncert", "film", "dzieci"],
        )


def _ensure_user(
    session,
    *,
    email: str,
    password: str,
    display_name: str,
    role: str,
    categories: list[str],
) -> None:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name=display_name,
            locale="pl",
            role=role,
        )
        user.profile = UserProfile(category_slugs=categories, free_only=False)
        session.add(user)
    else:
        user.role = role
        user.is_active = True
        if user.profile is None:
            user.profile = UserProfile(category_slugs=categories, free_only=False)
        elif not user.profile.category_slugs:
            user.profile.category_slugs = categories


if __name__ == "__main__":
    seed()
    print(
        f"Seeded {len(CATEGORIES)} categories, {len(VENUES)} venues, {len(SOURCES)} sources, "
        f"users {ADMIN_EMAIL} / {DEMO_EMAIL}."
    )

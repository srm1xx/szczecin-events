from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.scraping.normalize import dedup_key, fold, guess_category, html_to_text, parse_price


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Teatr Kana - wstęp wolny", (Decimal(0), Decimal(0), True)),
        ("Bilety 30 zł, studenci 20 zł", (Decimal(20), Decimal(30), False)),
        ("bilet: 25,50 PLN", (Decimal("25.50"), Decimal("25.50"), False)),
        ("Wydarzenie bezpłatne", (Decimal(0), Decimal(0), True)),
        ("brak informacji", (None, None, None)),
        (None, (None, None, None)),
    ],
)
def test_parse_price(text: str | None, expected: tuple) -> None:
    assert parse_price(text) == expected


def test_fold_strips_polish_diacritics() -> None:
    assert fold("Wieczór JAZZOWY – Łódź, Żółć!") == "wieczor jazzowy lodz zolc"


def test_html_to_text_keeps_paragraphs() -> None:
    text = html_to_text("<p>Pierwszy akapit.</p><p>Drugi<br>z linią.</p>")
    assert text == "Pierwszy akapit.\n\nDrugi\nz linią."


def test_dedup_key_uses_local_time_and_folded_title() -> None:
    # 23:30 UTC is already the next day in Warsaw.
    starts_at = datetime(2026, 11, 14, 23, 30, tzinfo=UTC)
    assert dedup_key("Wieczór jazzowy!", starts_at) == "2026-11-15 00:30|wieczor jazzowy"


def test_dedup_key_keeps_same_day_shows_apart() -> None:
    morning = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
    noon = datetime(2026, 12, 5, 11, 0, tzinfo=UTC)
    assert dedup_key("RANIUTTO", morning) != dedup_key("RANIUTTO", noon)


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (("Koncert symfoniczny", "KARŁOWICZ FEST"), "koncert"),
        ((None, "„Głupi Jaś” – spektakl familijny"), "dzieci"),
        ((None, "Pamiętam Was", "Spotkanie autorskie i promocja książki"), "edukacja"),
        (("Wystawa", "Dymy nad Bieszczadami"), "wystawa"),
        ((None, "Coś zupełnie innego"), None),
        (("Hype Disco Festiwal 2026", None, "Koncert"), "impreza"),
        (("Andrzejkowy bal maskowy",), "impreza"),
        (("Lodowisko przy Enea Arenie", None, "Event"), "sport"),
        (("King Szczecin – Dziki Warszawa", None, "Mecz"), "sport"),
        (("XTB KSW 123", None, "Event"), "sport"),
        # "impreza" alone is too broad in Polish; "Partyka" must not look like a party.
        (("AfryKamera", "największa w Polsce impreza poświęcona kulturze"), None),
        (
            ("Ola Onabulé Quartet – Jazz pod choinkę", "w tym Eda Partyka, Magnusa Lindgrena"),
            "koncert",
        ),
        (("Ciało – Umysł – Emocje", "kondycji sportowca ani żadnego doświadczenia"), None),
    ],
)
def test_guess_category(texts: tuple, expected: str | None) -> None:
    assert guess_category(*texts) == expected

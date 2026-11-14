import re
import unicodedata
from datetime import datetime
from decimal import Decimal

from bs4 import BeautifulSoup

from app.scraping.base import WARSAW

_FREE_RE = re.compile(r"wst[eę]p\s+(wolny|bezp[lł]atny|darmowy)|bezp[lł]atn|za\s+darmo|\bfree\b", re.I)
_PRICE_RE = re.compile(r"(\d+(?:[.,]\d{1,2})?)\s*(?:z[lł]|pln)", re.I)

# Checked in order; the first category whose stem appears in the (unaccented, lowercased) text wins.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("dzieci", ("dla dzieci", "familijn", "rodzinn", "bajk", "malucho")),
    ("edukacja", ("warsztat", "wyklad", "autorsk", "ksiazk", "konferencj", "szkoleni", "lekcj", "seminar")),
    ("film", (" film", " kino", "seans")),
    ("koncert", ("koncert", "recital", "symfoni", "jazz", "orkiestr", "kameraln")),
    ("teatr", ("spektakl", "teatr", "monodram", "przedstawieni", "opera", "balet", "kabaret", "musical")),
    ("wystawa", ("wystaw", "galeri", "wernisaz", "ekspozycj", "malarstw", "fotografi")),
    ("festiwal", ("festiwal", "jarmark")),
    ("impreza", ("potancowk", "dancing", "impreza", " dj ")),
    ("sport", ("mecz", " bieg ", "turniej", "zawody", "joga", "fitness")),
    ("spotkanie", ("spotkani", "dyskusj", "debat", "meetup")),
]


def clean_text(value: str | None) -> str | None:
    if not value:
        return None
    text = re.sub(r"\s+", " ", value).strip()
    return text or None


def html_to_text(html: str | None) -> str | None:
    if not html:
        return None
    return clean_text(BeautifulSoup(html, "lxml").get_text(" "))


def fold(text: str) -> str:
    """Lowercase, strip Polish diacritics and collapse everything except letters and digits."""
    text = text.lower().replace("ł", "l")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def parse_price(text: str | None) -> tuple[Decimal | None, Decimal | None, bool | None]:
    if not text:
        return None, None, None
    if _FREE_RE.search(text):
        return Decimal(0), Decimal(0), True
    prices = [Decimal(p.replace(",", ".")) for p in _PRICE_RE.findall(text)]
    if not prices:
        return None, None, None
    low, high = min(prices), max(prices)
    return low, high, high == 0


def dedup_key(title: str, starts_at: datetime) -> str:
    return f"{starts_at.astimezone(WARSAW):%Y-%m-%d %H:%M}|{fold(title)[:150]}"


def guess_category(*texts: str | None) -> str | None:
    for text in texts:
        if not text:
            continue
        folded = f" {fold(text)} "
        for slug, stems in CATEGORY_RULES:
            if any(stem in folded for stem in stems):
                return slug
    return None

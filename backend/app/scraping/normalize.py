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
    (
        "sport",
        (
            "mecz",
            " sport ",
            "lodowisk",
            "hokej",
            "koszykow",
            "siatkow",
            "pilkarsk",
            "pilka nozna",
            " bieg ",
            "turniej",
            "zawody",
            " joga ",
            "fitness",
            " ksw ",
            " mma ",
            "boks",
            "king szczecin",
            "chemik police",
            "pogon szczecin",
            "handball",
            "orlen basket",
            "plusliga",
        ),
    ),
    (
        "impreza",
        (
            "impreza klubow",
            "impreza tanecz",
            "disco",
            " party ",
            "afterparty",
            " bal ",
            "bal maskow",
            "potancowk",
            "dancing",
            "klubow",
            " dj ",
            "nightlife",
            "bass planet",
            "techno",
            "house music",
            " klub ",
            "night club",
        ),
    ),
    (
        "edukacja",
        (
            "warsztat",
            "wyklad",
            "autorsk",
            "ksiazk",
            "konferencj",
            "szkoleni",
            " lekcj",
            "seminar",
            "zwiedzan",
        ),
    ),
    ("film", (" film", " kino", "seans")),
    ("koncert", ("koncert", "recital", "symfoni", "jazz", "orkiestr", "kameraln")),
    (
        "teatr",
        (
            "spektakl",
            "teatr",
            "monodram",
            "przedstawieni",
            "opera",
            "balet",
            "kabaret",
            "musical",
            "stand up",
        ),
    ),
    ("wystawa", ("wystaw", "galeri", "wernisaz", "ekspozycj", "malarstw", "fotografi")),
    ("festiwal", ("festiwal", "jarmark", " targi ")),
    ("spotkanie", ("spotkani", "dyskusj", "debat", "meetup")),
]

# Site labels that say nothing useful – ignore them so the title can decide.
_WEAK_HINTS = frozenset({"event", "inne", "other", "wydarzenie", "aktualnosci"})


# Genitive month names as they appear in dates ("8 listopada"), keyed by their folded stem.
PL_MONTHS = {
    "stycz": 1,
    "lut": 2,
    "mar": 3,
    "kwie": 4,
    "maj": 5,
    "czerw": 6,
    "lip": 7,
    "sierp": 8,
    "wrze": 9,
    "pazdz": 10,
    "listop": 11,
    "grud": 12,
}


def month_number(name: str) -> int | None:
    folded = fold(name)
    return next((number for stem, number in PL_MONTHS.items() if folded.startswith(stem)), None)


def clean_text(value: str | None) -> str | None:
    if not value:
        return None
    text = re.sub(r"\s+", " ", value).strip()
    return text or None


def html_to_text(html: str | None) -> str | None:
    """Plain text with paragraph breaks kept, so the event page can render readable blocks."""
    if not html:
        return None
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(["p", "div", "li", "h1", "h2", "h3", "h4", "tr", "blockquote"]):
        tag.insert_before("\n")
        tag.append("\n")
    text = soup.get_text("")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text or None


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


_CANCELLED_RE = re.compile(r"^\s*odwołan[aey]\s*[:!–-]+\s*", re.I)


def split_cancelled(title: str) -> tuple[str, bool]:
    """'ODWOŁANE: Loft Mini Champs' -> ('Loft Mini Champs', True)."""
    match = _CANCELLED_RE.match(title)
    return (title[match.end() :], True) if match else (title, False)


def dedup_key(title: str, starts_at: datetime) -> str:
    return f"{starts_at.astimezone(WARSAW):%Y-%m-%d %H:%M}|{fold(title)[:150]}"


def guess_category(*texts: str | None) -> str | None:
    """First matching rule across the texts wins. Bare labels like 'Event'/'Inne' are ignored."""
    blobs = [f" {fold(text)} " for text in texts if text and fold(text) not in _WEAK_HINTS]
    for slug, stems in CATEGORY_RULES:
        if any(stem in blob for blob in blobs for stem in stems):
            return slug
    return None

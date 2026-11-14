import re

from app.scraping.adapters.tribe import TribeEventsAdapter

# Titles are prefixed with the dates, e.g. "14 i 28.11. / „Głupi Jaś” – spektakl familijny",
# and cancellations are announced in that prefix: "14.11. – odwołane / Śladami bogiń".
_PREFIX_RE = re.compile(r"^(?P<prefix>[\d\s.,i–-]+(?:odwołane|odwołany|odwołana)?[\s–-]*)/\s*", re.I)


class Muz13Adapter(TribeEventsAdapter):
    """Dom Kultury „13 Muz” – The Events Calendar, with the dates repeated in front of each title."""

    def __init__(self) -> None:
        super().__init__("muz13", "https://13muz.eu")

    def clean_title(self, title: str) -> tuple[str, bool]:
        prefix = _PREFIX_RE.match(title)
        if prefix is None:
            return title.strip(), False
        return title[prefix.end() :].strip(), "odwoł" in prefix["prefix"].lower()

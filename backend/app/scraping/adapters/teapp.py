import json
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

Venue = tuple[str, str]


class TeappRepertoireAdapter:
    """Theatres on the teapp platform: the site's own /api/repertoire lists every upcoming performance."""

    def __init__(
        self, key: str, site_url: str, show_path: str, venue_for_stage: Callable[[str], Venue]
    ) -> None:
        self.key = key
        self.site_url = site_url
        self.show_path = show_path
        self.venue_for_stage = venue_for_stage

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        response = client.get(f"{self.site_url}/api/repertoire", params={"lang": "pl"})
        yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        events = []
        for item in json.loads(page.body).get("events", []):
            show = item.get("showEvent") or {}
            if item.get("hiddenFromRepertoire") or not show.get("slug"):
                continue
            starts_at = datetime.fromisoformat(item["date"].replace("Z", "+00:00")).astimezone(UTC)
            if starts_at.astimezone(WARSAW).date() < today:
                continue

            stage = clean_text((item.get("stage") or {}).get("name")) or ""
            venue_name, venue_address = self.venue_for_stage(stage)
            ages = [c["title"] for c in item.get("ageCategories") or [] if c.get("title")]
            kinds = [c["title"] for c in item.get("repertoireCategories") or [] if c.get("title")]
            events.append(
                ScrapedEvent(
                    # one show page serves every date, so the performance id tells the dates apart
                    url=f"{self.site_url}{self.show_path}/{show['slug']}#{item['repertoireEventId']}",
                    title=clean_text(item.get("title") or show.get("title")) or "",
                    starts_at=starts_at,
                    description=f"Scena: {stage}" if stage else None,
                    venue_name=venue_name,
                    venue_address=venue_address,
                    category_hint=", ".join(kinds + [f"dla {age}" for age in ages]) or None,
                    default_category="teatr",
                    extraction_method="api",
                )
            )
        return [event for event in events if event.title]


def wspolczesny_venue(stage: str) -> Venue:
    if "mały" in stage.lower():
        return "Teatr Mały", "Deptak Bogusława 6"
    return "Teatr Współczesny", "Wały Chrobrego 3"


def pleciuga_venue(stage: str) -> Venue:
    return "Teatr Lalek Pleciuga", "plac Teatralny 1"


WSPOLCZESNY = TeappRepertoireAdapter(
    "wspolczesny", "https://wspolczesny.szczecin.pl", "/pl/spektakle", wspolczesny_venue
)
PLECIUGA = TeappRepertoireAdapter("pleciuga", "https://pleciuga.pl", "/spektakl", pleciuga_venue)

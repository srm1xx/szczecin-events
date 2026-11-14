from collections.abc import Iterator
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

LIST_URL = "https://trafo.art/category/wydarzenia/"
VENUE_NAME = "Trafostacja Sztuki"
VENUE_ADDRESS = "ul. Świętego Ducha 4"


class TrafoAdapter:
    """Trafostacja Sztuki – one WordPress category page; each post carries its dates as data-* rows."""

    key = "trafo"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        response = client.get(LIST_URL)
        yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        events = []
        for post in soup.select("section.block-postlink"):
            link = post.select_one("a[href]")
            heading = post.select_one("h2.title")
            rows = post.select("tr[data-fulldate]")
            if link is None or heading is None or not rows:
                continue
            title = " · ".join(filter(None, (clean_text(s) for s in heading.stripped_strings)))
            image = post.select_one(".pix img[src]")
            lead = _text(post.select_one(".lead"))

            for row in rows:
                starts_at = _local(str(row["data-fulldate"]))
                ends_at = _local(str(row.get("data-dateend") or "")) if row.get("data-dateend") else None
                if ends_at is not None and ends_at.date() <= starts_at.date():
                    ends_at = None
                if (ends_at or starts_at).date() < today:
                    continue
                kind = _text(row.select_one(".subtitle"))
                url = str(link["href"])
                events.append(
                    ScrapedEvent(
                        url=f"{url}#{starts_at:%Y-%m-%dT%H:%M}" if len(rows) > 1 else url,
                        title=title,
                        starts_at=starts_at,
                        ends_at=ends_at,
                        description=lead,
                        venue_name=VENUE_NAME,
                        venue_address=VENUE_ADDRESS,
                        image_url=str(image["src"]) if image else None,
                        category_hint=kind,
                        default_category="wystawa",
                        extraction_method="parser",
                    )
                )
        return [event for event in events if event.title]


def _local(value: str) -> datetime:
    """'2026-11-18 18:00' or a bare '2026-11-18' in Warsaw time."""
    value = value.strip()
    return datetime.fromisoformat(value if " " in value else f"{value} 00:00").replace(tzinfo=WARSAW)


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None

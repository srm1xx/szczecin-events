"""Venue coordinates from OpenStreetMap's Nominatim.

The public instance allows one request per second from an identified client
(https://operations.osmfoundation.org/policies/nominatim/), so venues are geocoded one at a time
and the result is stored on the venue; a venue is only looked up while it has no coordinates.
"""

import logging
import re
import time

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Venue

log = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
REQUEST_INTERVAL_S = 1.1
# Szczecin's administrative area, so a street name shared with another town cannot match there
SZCZECIN_VIEWBOX = "14.44,53.55,14.81,53.33"


ABBREVIATIONS = [
    (re.compile(r"^(ul|al)\.\s*", re.IGNORECASE), ""),
    (re.compile(r"^pl\.\s*", re.IGNORECASE), "Plac "),
    (re.compile(r"\bśw\.\s*św\.\s*", re.IGNORECASE), "Świętych "),
]


def street_query(address: str) -> str:
    """'ul. Małopolska 48' -> '48 Małopolska': Nominatim wants the number first, unabbreviated."""
    street = address.strip()
    for pattern, replacement in ABBREVIATIONS:
        street = pattern.sub(replacement, street)
    match = re.match(r"^(.*?)\s+(\d+[a-zA-Z]?)(?:/\d+)?$", street)
    return f"{match.group(2)} {match.group(1)}" if match else street


def geocode(client: httpx.Client, params: dict[str, str]) -> tuple[float, float] | None:
    response = client.get(
        NOMINATIM_URL,
        params={
            **params,
            "format": "jsonv2",
            "limit": 1,
            "countrycodes": "pl",
            "viewbox": SZCZECIN_VIEWBOX,
            "bounded": 1,
        },
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


def venue_queries(venue: Venue) -> list[dict[str, str]]:
    queries = []
    if venue.address:
        queries.append({"street": street_query(venue.address), "city": venue.city})
    queries.append({"q": f"{venue.name}, {venue.city}"})
    return queries


def geocode_missing(session: Session) -> int:
    settings = get_settings()
    venues = session.scalars(select(Venue).where(Venue.lat.is_(None))).all()
    if not venues:
        return 0

    found = 0
    agent = settings.scraper_user_agent
    if settings.contact_email:
        agent = f"{agent} {settings.contact_email}"
    headers = {"User-Agent": agent}
    requests_made = 0
    with httpx.Client(headers=headers, timeout=15) as client:
        for venue in venues:
            for params in venue_queries(venue):
                if requests_made:
                    time.sleep(REQUEST_INTERVAL_S)
                requests_made += 1
                try:
                    point = geocode(client, params)
                except httpx.HTTPError as exc:
                    log.warning("Geocoding %s failed: %s", params, exc)
                    break
                if point:
                    venue.lat, venue.lng = point
                    found += 1
                    break
            else:
                log.info("No coordinates for %s", venue.name)
    log.info("Geocoded %d of %d venues", found, len(venues))
    return found


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    with SessionLocal.begin() as session:
        geocode_missing(session)


if __name__ == "__main__":
    main()

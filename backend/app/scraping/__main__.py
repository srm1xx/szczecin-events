"""Run scrapers from the command line: `python -m app.scraping [--dry-run] [parser_key ...]`."""

import argparse
import logging
from datetime import datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Source
from app.scraping.adapters import ADAPTERS
from app.scraping.base import WARSAW
from app.scraping.http import PoliteClient
from app.scraping.normalize import guess_category
from app.scraping.pipeline import run_all, run_source


def dry_run(keys: list[str]) -> None:
    """Fetch and parse without touching the database, and print what each adapter found."""
    today = datetime.now(WARSAW).date()
    for key in keys or list(ADAPTERS):
        adapter = ADAPTERS[key]
        events = []
        with PoliteClient(get_settings().scraper_user_agent, 2.0) as client:
            for page in adapter.fetch_pages(client, today):
                events.extend(adapter.parse(page, today))
        urls = {event.url for event in events}
        print(f"== {key}: {len(events)} events, {len(urls)} unique urls, {client.requests_made} requests")
        for event in sorted(events, key=lambda e: e.starts_at)[:6]:
            category = guess_category(event.category_hint, event.title, event.description)
            until = f" -> {event.ends_at:%d.%m}" if event.ends_at else ""
            print(
                f"   {event.starts_at.astimezone(WARSAW):%d.%m %H:%M}{until} | {event.title[:60]}"
                f" | {event.venue_name} | {category or event.default_category} | img={bool(event.image_url)}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape event sources")
    parser.add_argument("sources", nargs="*", help="parser keys to run (default: all active sources)")
    parser.add_argument("--dry-run", action="store_true", help="parse and print, do not store anything")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.dry_run:
        dry_run(args.sources)
        return
    if not args.sources:
        run_all()
        return
    with SessionLocal() as session:
        source_ids = session.scalars(select(Source.id).where(Source.parser_key.in_(args.sources))).all()
    for source_id in source_ids:
        run_source(source_id)


if __name__ == "__main__":
    main()

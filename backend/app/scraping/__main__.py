"""Run scrapers from the command line: `python -m app.scraping [parser_key ...]`."""

import argparse
import logging

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Source
from app.scraping.pipeline import run_all, run_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape event sources")
    parser.add_argument("sources", nargs="*", help="parser keys to run (default: all active sources)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if not args.sources:
        run_all()
        return
    with SessionLocal() as session:
        source_ids = session.scalars(select(Source.id).where(Source.parser_key.in_(args.sources))).all()
    for source_id in source_ids:
        run_source(source_id)


if __name__ == "__main__":
    main()

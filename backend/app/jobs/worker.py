"""Background worker that scrapes all active sources on a fixed interval."""

import logging
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.embeddings.jobs import run_embedding_pass
from app.geo import geocode_missing
from app.scraping.base import WARSAW
from app.scraping.pipeline import run_all

log = logging.getLogger(__name__)


def collect() -> None:
    run_all()
    try:
        with SessionLocal.begin() as session:
            geocode_missing(session)
    except Exception:
        log.exception("Geocoding venues failed")
    try:
        run_embedding_pass()
    except Exception:
        log.exception("Embedding pass failed")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    scheduler = BlockingScheduler(timezone=WARSAW)
    scheduler.add_job(
        collect,
        "interval",
        hours=get_settings().scrape_interval_hours,
        next_run_time=datetime.now(WARSAW),
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()


if __name__ == "__main__":
    main()

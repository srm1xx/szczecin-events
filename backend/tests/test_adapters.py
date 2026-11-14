import json
from datetime import UTC, date, datetime
from decimal import Decimal

from app.scraping.adapters.filharmonia import FilharmoniaAdapter
from app.scraping.adapters.muz13 import Muz13Adapter
from app.scraping.adapters.teatr_kana import TeatrKanaAdapter
from app.scraping.base import WARSAW, FetchedPage

TODAY = date(2026, 11, 14)


def test_muz13_parses_tribe_api_payload() -> None:
    payload = {
        "events": [
            {
                "id": 77933,
                "title": "14 i 28.11. / „Głupi Jaś” &#8211; spektakl familijny",
                "url": "https://13muz.eu/event/glupi-jas/",
                "utc_start_date": "2026-11-14 11:00:00",
                "utc_end_date": "2026-11-28 12:00:00",
                "description": "<p>Teatrzyk <b>Bajto</b> zaprasza</p>",
                "cost": "20 zł",
                "cost_details": {"values": ["20"]},
                "categories": [],
                "venue": {"venue": "Dom Kultury „13 Muz”", "address": "Plac Żołnierza Polskiego 2"},
                "image": False,
            }
        ],
        "total_pages": 1,
    }
    [event] = Muz13Adapter().parse(FetchedPage("https://13muz.eu/api", json.dumps(payload)), TODAY)

    assert event.title == "„Głupi Jaś” – spektakl familijny"
    assert event.starts_at == datetime(2026, 11, 14, 11, 0, tzinfo=UTC)
    assert event.description == "Teatrzyk Bajto zaprasza"
    assert event.venue_address == "Plac Żołnierza Polskiego 2"
    assert (event.price_min, event.price_max, event.is_free) == (Decimal(20), Decimal(20), False)
    assert event.image_url is None
    assert event.extraction_method == "api"
    assert event.cancelled is False


def test_muz13_detects_cancelled_events() -> None:
    payload = {
        "events": [
            {
                "title": "14.11. – odwołane / Śladami bogiń – Koncert Wielozmysłowy",
                "url": "https://13muz.eu/event/sladami-bogin/",
                "utc_start_date": "2026-11-14 18:00:00",
            }
        ]
    }
    [event] = Muz13Adapter().parse(FetchedPage("https://13muz.eu/api", json.dumps(payload)), TODAY)

    assert event.cancelled is True
    assert event.title == "Śladami bogiń – Koncert Wielozmysłowy"


FILHARMONIA_HTML = """
<div class="event past_event"><div class="title past_event">
  <time datetime="2026-11-06T13:00:00+01:00"></time>
  <div class="info"><a href="/wydarzenia/1-Old">Old</a></div></div></div>
<div class="event event_ext"><div>02 GRU, 19:30 - <a href="/aktualnosci/2839-X">External</a></div></div>
<div class="event"><div class="title">
  <time datetime="2026-11-14T12:00:00+01:00"></time>
  <div class="info"><span class="period">Art.Room</span>
  <a href="/wydarzenia/2644-Dymy">Dymy nad Bieszczadami</a>
  <span class="offer">Wystawa</span></div></div></div>
<div class="event"><div class="title">
  <time datetime="2026-11-20T12:00:00+01:00"></time>
  <div class="info"><a href="/wydarzenia/2644-Dymy">Dymy nad Bieszczadami</a>
  <span class="offer">Wystawa</span></div>
</div></div>
<div class="event"><div class="title">
  <time datetime="2026-12-11T19:00:00+01:00"></time>
  <div class="info"><a href="/wydarzenia/2561-Fest">KARŁOWICZ FEST | Inauguracja</a>
  <span class="offer">Koncert symfoniczny</span></div></div></div>
"""


def test_filharmonia_skips_past_and_external_and_merges_exhibition_days() -> None:
    page = FetchedPage("https://filharmonia.szczecin.pl/pl/wydarzenia", FILHARMONIA_HTML)
    exhibition, concert = FilharmoniaAdapter().parse(page, TODAY)

    assert exhibition.url == "https://filharmonia.szczecin.pl/wydarzenia/2644-Dymy"
    assert exhibition.starts_at == datetime(2026, 11, 14, 12, 0, tzinfo=WARSAW)
    assert exhibition.ends_at == datetime(2026, 11, 20, 12, 0, tzinfo=WARSAW)
    assert exhibition.description == "Wystawa · Art.Room"
    assert concert.title == "KARŁOWICZ FEST | Inauguracja"
    assert concert.category_hint == "Koncert symfoniczny"
    assert concert.ends_at is None


KANA_HTML = """
<a href="https://teatrkana.pl/pl/kalendarium/stare-2026-11-01">
  <div><time datetime="2026-11-01"></time><span>18:00</span></div><h4>Stare</h4></a>
<a href="https://teatrkana.pl/pl/kalendarium/pamietam-was-2026-11-29">
  <div role="img" style="background-image: url(https://teatrkana.pl/images/events/a.webp);"></div>
  <div class="flex-1"><div>
    <time datetime="2026-11-29"><span>29 lis</span></time>
    <span>18:00</span><span class="opacity-75">Teatr Kana - wstęp wolny</span>
  </div>
  <h4> Pamiętam Was </h4><p> Spotkanie autorskie </p></div></a>
"""


def test_teatr_kana_parses_cards_from_today_on() -> None:
    page = FetchedPage("https://teatrkana.pl/pl/kalendarium?view=month&date=2026-11", KANA_HTML)
    [event] = TeatrKanaAdapter().parse(page, TODAY)

    assert event.title == "Pamiętam Was"
    assert event.starts_at == datetime(2026, 11, 29, 18, 0, tzinfo=WARSAW)
    assert event.venue_name == "Teatr Kana"
    assert event.is_free is True
    assert event.image_url == "https://teatrkana.pl/images/events/a.webp"
    assert event.description == "Spotkanie autorskie"

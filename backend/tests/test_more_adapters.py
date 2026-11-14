import json
from datetime import UTC, date, datetime

from app.scraping.adapters.enea_arena import EneaArenaAdapter
from app.scraping.adapters.muzeum import MuzeumAdapter
from app.scraping.adapters.opera import OperaAdapter
from app.scraping.adapters.pionier import PionierAdapter
from app.scraping.adapters.teapp import PLECIUGA, WSPOLCZESNY
from app.scraping.adapters.teatr_polski import TeatrPolskiAdapter
from app.scraping.adapters.trafo import TrafoAdapter
from app.scraping.adapters.tribe import TribeEventsAdapter
from app.scraping.adapters.zamek import ZamekAdapter
from app.scraping.base import WARSAW, FetchedPage, combine_pages
from app.scraping.normalize import split_cancelled

TODAY = date(2026, 11, 14)


def test_teapp_gives_each_performance_its_own_url_and_maps_stages() -> None:
    payload = {
        "events": [
            {
                "repertoireEventId": "old",
                "title": "Lalka",
                "date": "2026-11-13T18:00:00.000Z",
                "showEvent": {"slug": "lalka"},
            },
            {
                "repertoireEventId": "a1",
                "title": "Lalka",
                "date": "2026-11-18T18:00:00.000Z",
                "showEvent": {"slug": "lalka"},
                "stage": {"name": "Teatr Mały"},
                "ageCategories": [{"title": "dzieci"}],
            },
            {
                "repertoireEventId": "a2",
                "title": "Ukryty",
                "date": "2026-11-18T18:00:00.000Z",
                "hiddenFromRepertoire": True,
                "showEvent": {"slug": "ukryty"},
            },
        ]
    }
    [event] = WSPOLCZESNY.parse(
        FetchedPage("https://wspolczesny.szczecin.pl/api", json.dumps(payload)), TODAY
    )

    assert event.url == "https://wspolczesny.szczecin.pl/pl/spektakle/lalka#a1"
    assert event.starts_at == datetime(2026, 11, 18, 18, 0, tzinfo=UTC)
    assert (event.venue_name, event.venue_address) == ("Teatr Mały", "Deptak Bogusława 6")
    assert event.category_hint == "dla dzieci"
    assert PLECIUGA.show_path == "/spektakl"


OPERA_HTML = """
<article about="/node/1907" class="node event event--teaser event-pass">
  <div class="event__teaser-small__day">09</div><div class="event__teaser-small__date">11 / 2026</div>
  <div class="event__teaser-small__time"> 09:00</div>
  <a href="/repertuar/uwerturka"><article class="performance performance--teaser-small">
  <h2><span>Uwerturka</span></h2></article></a></article>
<article about="/node/1950" class="node event event--teaser">
  <div class="event__teaser-small__day">21</div><div class="event__teaser-small__date">11 / 2026</div>
  <div class="event__teaser-small__time"> 19:00</div>
  <a href="/repertuar/madama-butterfly"><article class="performance performance--teaser-small">
  <div class="performance__field-img"><img src="/sites/default/files/mb.jpg"></div>
  <h2><span>Madama Butterfly </span></h2><div class="performance__category"><div>Opera</div></div>
  </article></a></article>
"""


def test_opera_reads_month_page_and_skips_past_dates() -> None:
    [event] = OperaAdapter().parse(
        FetchedPage("https://opera.szczecin.pl/repertuar/202611", OPERA_HTML), TODAY
    )

    assert event.title == "Madama Butterfly"
    assert event.url == "https://opera.szczecin.pl/repertuar/madama-butterfly#1950"
    assert event.starts_at == datetime(2026, 11, 21, 19, 0, tzinfo=WARSAW)
    assert event.image_url == "https://opera.szczecin.pl/sites/default/files/mb.jpg"
    assert event.category_hint == "Opera"


POLSKI_HTML = """
<table id="showlisttable"><tbody>
<tr class="trline"><td class="datecol" rowspan="2"><h2>2</h2>środa</td>
  <td class="infocol"><a class="moreinfo" href="/spektakle/23/pornograf">Pornograf</a><p>450. raz!</p></td>
  <td class="timecol"><b>19:00</b></td><td class="sceancol">Szekspirowska</td></tr>
<tr class="trline"><td class="infocol"><a class="moreinfo" href="/spektakle/72/maz">Mąż mojej żony</a></td>
  <td class="timecol"><b>22:00</b></td><td class="sceancol">Kameralna</td></tr>
</tbody></table>
"""


def test_teatr_polski_carries_the_day_across_rows_and_infers_the_year() -> None:
    page = FetchedPage("https://teatrpolski.eu/repertuar?l=0&m=01", POLSKI_HTML)
    first, second = TeatrPolskiAdapter().parse(page, TODAY)

    assert first.starts_at == datetime(2027, 1, 2, 19, 0, tzinfo=WARSAW)
    assert first.url == "https://teatrpolski.eu/spektakle/23/pornograf#2027-01-02T19:00"
    assert first.description == "Scena Szekspirowska · 450. raz!"
    assert second.title == "Mąż mojej żony"
    assert second.starts_at == datetime(2027, 1, 2, 22, 0, tzinfo=WARSAW)


TRAFO_HTML = """
<section class="block-postlink"><a href="https://trafo.art/protezy/">
  <div class="pix"><img src="https://trafo.art/p.jpg"></div>
  <h2 class="title">PROTEZY I CHMURY<br>wystawa</h2>
  <table>
    <tr data-date="2026-11-19" data-dateend="2026-12-04" data-fulldate="2026-11-19">
      <td class="maincol"><div class="subtitle"><span>Wystawa</span></div></td></tr>
    <tr data-date="2026-11-22" data-dateend="2026-11-22" data-fulldate="2026-11-22 12:00">
      <td class="maincol"><div class="subtitle"><span>Warsztaty</span></div></td></tr>
  </table><div class="lead">Opis</div></a></section>
<section class="block-postlink"><a href="https://trafo.art/stare/"><h2 class="title">Stare</h2>
  <table><tr data-date="2018-01-18" data-dateend="2018-01-18" data-fulldate="2018-01-18 18:00"></tr></table>
</a></section>
"""


def test_trafo_turns_each_date_row_into_an_event() -> None:
    exhibition, workshop = TrafoAdapter().parse(
        FetchedPage("https://trafo.art/category/wydarzenia/", TRAFO_HTML), TODAY
    )

    assert exhibition.title == "PROTEZY I CHMURY · wystawa"
    assert exhibition.url == "https://trafo.art/protezy/#2026-11-19T00:00"
    assert exhibition.ends_at == datetime(2026, 12, 4, 0, 0, tzinfo=WARSAW)
    assert exhibition.category_hint == "Wystawa"
    assert workshop.starts_at == datetime(2026, 11, 22, 12, 0, tzinfo=WARSAW)
    assert workshop.ends_at is None


def _zamek_month(day_blocks: str) -> str:
    return f"<html><body>{day_blocks}</body></html>"


ZAMEK_NOV = _zamek_month("""
<div class="date-30112026"><h3 class="title-date">30 listopada, poniedziałek</h3>
  <a class="flex events" href="https://zamek.szczecin.pl/wydarzenie/wystawy/dzieje/">
    <div class="event-time"><p>Wystawy</p></div>
    <div class="desc"><h5>Dzieje Księstwa</h5><p>Opis</p></div></a>
  <a class="flex events" href="https://zamek.szczecin.pl/wydarzenie/spotkania/rozmowy/">
    <div class="event-time"><p>Spotkania i Wykłady</p><p>18:00</p></div>
    <div class="desc"><h5>Rozmowy</h5></div></a>
  <a class="flex events" href="https://zamek.szczecin.pl/wydarzenie/x/odwolane/">
    <div class="event-time"><p></p></div><div class="desc"><h5>Odwołane wydarzenia</h5></div></a>
</div>""")
ZAMEK_DEC = _zamek_month("""
<div class="date-1122026"><h3 class="title-date">1 grudnia, wtorek</h3>
  <a class="flex events" href="https://zamek.szczecin.pl/wydarzenie/wystawy/dzieje/">
    <div class="event-time"><p>Wystawy</p></div><div class="desc"><h5>Dzieje Księstwa</h5></div></a>
</div>""")


def test_zamek_merges_untimed_entries_across_months_and_keeps_timed_ones_apart() -> None:
    page = combine_pages("https://zamek.szczecin.pl/kalendarium-wydarzen/", [ZAMEK_NOV, ZAMEK_DEC])
    exhibition, talk = ZamekAdapter().parse(page, TODAY)

    assert exhibition.starts_at == datetime(2026, 11, 30, 0, 0, tzinfo=WARSAW)
    assert exhibition.ends_at == datetime(2026, 12, 1, 0, 0, tzinfo=WARSAW)
    assert exhibition.category_hint == "Wystawy"
    assert talk.url == "https://zamek.szczecin.pl/wydarzenie/spotkania/rozmowy/#2026-11-30T18:00"


PIONIER_HTML = """
<div class="repertuar-list eventy full">
  <h2 class="naglowek" id="dzien_2026-11-13"> 13 listopada </h2>
  <div class="event_box"><h3><a href="https://pionier1907.pl/event/old"><span>OLD</span></a></h3>
    <h2> 12:00</h2></div>
  <h2 class="naglowek" id="dzien_2026-11-14"> 14 listopada </h2>
  <div class="event_box"><h3><a href="https://pionier1907.pl/event/la-perra"><span>La Perra</span></a></h3>
    <h2> 13:00<br/><small class="sala">Kiniarnia</small></h2></div>
</div>
"""


def test_pionier_reads_screenings_day_by_day() -> None:
    [event] = PionierAdapter().parse(FetchedPage("https://pionier1907.pl/repertuar/", PIONIER_HTML), TODAY)

    assert event.url == "https://pionier1907.pl/event/la-perra#2026-11-14T13:00"
    assert event.starts_at == datetime(2026, 11, 14, 13, 0, tzinfo=WARSAW)
    assert event.description == "Kiniarnia"


def _enea_card(dates: str, slug: str) -> str:
    return f"""<article class="wydarzenie"><div class="event-item__date"><span>{dates}</span> piątek</div>
      <div class="event-item__photo"><img src="s.jpg" srcset="s.jpg 292w, m.jpg 1070w, l.jpg 1920w"></div>
      <div class="event-item__content"><span class="event-item__content__category">Inne</span>
      <a href="https://eneaarena.pl/wydarzenie/{slug}/"><h3>{slug}</h3></a><p>Opis</p></div></article>"""


def test_enea_arena_reads_date_ranges_and_keeps_multi_month_events_once() -> None:
    nov = _enea_card("06.11.2026", "stare") + _enea_card("20.11.2026-28.02.2027", "lodowisko")
    dec = _enea_card("20.11.2026-28.02.2027", "lodowisko") + _enea_card("28-29.12.2026", "targi")
    rink, fair = EneaArenaAdapter().parse(
        combine_pages("https://eneaarena.pl/wydarzenia/", [nov, dec]), TODAY
    )

    assert rink.starts_at == datetime(2026, 11, 20, 0, 0, tzinfo=WARSAW)
    assert rink.ends_at == datetime(2027, 2, 28, 0, 0, tzinfo=WARSAW)
    assert rink.image_url == "m.jpg"
    assert fair.starts_at == datetime(2026, 12, 28, 0, 0, tzinfo=WARSAW)


MUZEUM_HTML = """
<div class="item-content">
  <div class="date-start"><time><span class="data-dokladna">22/10/2026</span></time></div>
  <div class="date-end"><time><span class="data-dokladna">7/2/2027</span></time></div>
  <div class="item-image-list" style="background-image: url(/images/a.jpg);"></div>
  <a class="title-link" href="/wystawy/czasowe/brejdak.html"><h2>Jola Brejdak</h2></a>
  <div itemprop="location"><span itemprop="name">Muzeum Sztuki Współczesnej</span>
  <span itemprop="address">ul. Staromłyńska 1</span></div></div>
<div class="item-content">
  <div class="date-start">
    <span class="data-dokladna">27/10/2026</span><span class="godzina">17:00</span></div>
  <a class="title-link" href="/wystawy/czasowe/otwarcie.html"><h2>Otwarcie</h2></a></div>
"""


def test_muzeum_keeps_running_exhibitions_and_drops_past_openings() -> None:
    [event] = MuzeumAdapter().parse(
        FetchedPage("https://muzeum.szczecin.pl/wystawy/czasowe.html", MUZEUM_HTML), TODAY
    )

    assert event.url == "https://muzeum.szczecin.pl/wystawy/czasowe/brejdak.html"
    assert event.ends_at == datetime(2027, 2, 7, 0, 0, tzinfo=WARSAW)
    assert event.venue_address == "ul. Staromłyńska 1"
    assert event.image_url == "https://muzeum.szczecin.pl/images/a.jpg"


def test_tribe_adapter_skips_listed_categories() -> None:
    payload = {
        "events": [
            {
                "title": "Zumba",
                "url": "u1",
                "utc_start_date": "2026-11-24 17:30:00",
                "categories": [{"name": "Zajęcia cykliczne"}],
            },
            {"title": "Spacer", "url": "u2", "utc_start_date": "2026-11-15 10:00:00", "categories": []},
        ]
    }
    adapter = TribeEventsAdapter("mok", "https://mok.szczecin.pl", skip_categories=("Zajęcia cykliczne",))
    [event] = adapter.parse(FetchedPage("https://mok.szczecin.pl/api", json.dumps(payload)), TODAY)

    assert event.title == "Spacer"
    assert adapter.api_url == "https://mok.szczecin.pl/wp-json/tribe/events/v1/events"


def test_split_cancelled() -> None:
    assert split_cancelled("ODWOŁANE: LOFT MINI CHAMPS") == ("LOFT MINI CHAMPS", True)
    assert split_cancelled("Odwołany – Koncert") == ("Koncert", True)
    assert split_cancelled("Odwołane wydarzenia 8 i 9 listopada") == (
        "Odwołane wydarzenia 8 i 9 listopada",
        False,
    )

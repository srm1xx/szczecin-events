from app.scraping.adapters.wiadomosci import _from_detail


def test_wiadomosci_detail_mapping() -> None:
    event = _from_detail(
        {
            "title": "Szczeciński Bieg Noworoczny 2027",
            "event_start": "2027-01-01 12:00:00",
            "event_end": "2027-01-01 15:00:00",
            "teaser": "Noworoczny bieg uliczny.",
            "body": "<p>Wstęp wolny. Start przy Wałach Chrobrego.</p>",
            "place": "Wały Chrobrego",
            "cover": "https://example.com/cover.webp",
            "url": "/wydarzenie/sport/szczecinski-bieg-noworoczny-2027",
            "category": {"slug": "sport", "name": "Sport"},
        },
        "https://wiadomosci.szczecin.eu/wydarzenia/wydarzenie/sport/szczecinski-bieg-noworoczny-2027",
    )
    assert event is not None
    assert event.title.startswith("Szczeciński Bieg")
    assert event.default_category == "sport"
    assert event.is_free is True
    assert event.image_url.endswith("cover.webp")
    assert "wydarzenia/wydarzenie/sport/" in event.url

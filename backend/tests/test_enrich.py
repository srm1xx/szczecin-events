from app.scraping.enrich import pick_image


def test_pick_image_prefers_og_image() -> None:
    html = """
    <html><head>
      <meta property="og:image" content="https://zamek.szczecin.pl/wp-content/uploads/2026/11/poster.jpg" />
    </head><body>
      <img src="https://zamek.szczecin.pl/wp-content/themes/zamek/img/piktogramy/white/6.png" />
    </body></html>
    """
    assert pick_image(html, "https://zamek.szczecin.pl/wydarzenie/x/") == (
        "https://zamek.szczecin.pl/wp-content/uploads/2026/11/poster.jpg"
    )


def test_pick_image_skips_pictograms_and_uses_plakat() -> None:
    html = """
    <html><body>
      <img src="/themes/x/icon-logo.png" />
      <img class="plakat" src="/wp-content/uploads/2025/08/film.jpeg" />
    </body></html>
    """
    assert pick_image(html, "https://pionier1907.pl/event/film") == (
        "https://pionier1907.pl/wp-content/uploads/2025/08/film.jpeg"
    )


def test_pick_image_prefers_full_teapp_upload_over_styles_thumb() -> None:
    html = """
    <img srcSet="https://api.wspolczesny.teapp.pl/uploads/2026-01/images/styles/360_full-olo.webp 1x"
         src="https://api.wspolczesny.teapp.pl/uploads/2026-01/images/1767_full-olo.jpg"/>
    """
    assert pick_image(html, "https://wspolczesny.szczecin.pl/pl/spektakle/x") == (
        "https://api.wspolczesny.teapp.pl/uploads/2026-01/images/1767_full-olo.jpg"
    )

from app.text.structure import structure_description


def _types(result):
    return [block.type for block in result.blocks]


def test_service_line_becomes_note():
    result = structure_description("Koncert symfoniczny · KONCERTY SYMFONICZNE 2026/2027")
    assert result.blocks == []
    assert result.note == "Koncert symfoniczny · KONCERTY SYMFONICZNE 2026/2027"


def test_single_sentence_stays_description():
    result = structure_description("Wystawa prac młodych artystów ze Szczecina.")
    assert result.note is None
    assert _types(result) == ["paragraph"]


def test_drops_leading_date_and_builds_lineup_list():
    text = (
        "13.12.2026 niedziela g. 18:00\n\n"
        "Ola Onabulé (wokal)\n\nGilad Atzmon (saksofon)\n\nSami Amiris (fortepian)\n\n"
        "Brytyjsko-nigeryjski piosenkarz jest jednym z najwybitniejszych wokalistów naszych czasów, "
        "który zyskał uznanie krytyków i publiczności na całym świecie."
    )
    result = structure_description(text, "Ola Onabulé Quartet")
    assert _types(result) == ["list", "paragraph"]
    assert result.blocks[0].items[1] == "Gilad Atzmon (saksofon)"


def test_heading_with_dash_bullets_and_credit():
    text = (
        "Zapraszamy na wyjątkowe spotkanie z dawnymi tańcami.\n\n"
        "W programie:\n\n"
        "– pokazy tańców dawnych\n\n– spektakl „Bajka o zagubionym uśmiechu”\n\n"
        "fot. Katarzyna Bazylińska"
    )
    result = structure_description(text)
    assert _types(result) == ["paragraph", "heading", "list", "note"]
    assert result.blocks[1].text == "W programie"
    assert result.blocks[2].items == ["pokazy tańców dawnych", "spektakl „Bajka o zagubionym uśmiechu”"]


def test_opening_hours_pairs_become_list():
    text = "Godziny otwarcia:\n\nponiedziałek\n16:00 – 19:00\n\nwtorek i środa\n17:00 – 21:00\n\nczwartek\n16:00 – 21:00"
    result = structure_description(text)
    assert _types(result) == ["heading", "list"]
    assert result.blocks[1].items[0] == "poniedziałek: 16:00 – 19:00"


def test_long_paragraph_is_split_on_sentences():
    sentence = "To jest dość długie zdanie opisujące wydarzenie w Szczecinie, m.in. koncert i warsztaty. "
    result = structure_description(sentence * 12)
    assert len(result.blocks) > 1
    assert all(block.type == "paragraph" for block in result.blocks)
    assert "m.in. koncert" in result.blocks[0].text


def test_price_pairs_and_enumeration():
    text = (
        "Cennik:\n\nbilet normalny 60 min\n\n23 zł\n\nbilet ulgowy 60 min\n\n18 zł\n\n"
        "Bilety ulgowe przysługują:\n\n"
        "dzieciom i młodzieży szkolnej (za okazaniem ważnej legitymacji szkolnej),\n\n"
        "emerytom i rencistom (za okazaniem ważnej legitymacji emeryta lub rencisty)."
    )
    result = structure_description(text)
    assert _types(result) == ["heading", "list", "heading", "list"]
    assert result.blocks[1].items == ["bilet normalny 60 min — 23 zł", "bilet ulgowy 60 min — 18 zł"]
    assert len(result.blocks[3].items) == 2


def test_bilingual_post_keeps_polish_section():
    text = (
        "Wydarzenie w ramach jubileuszu.\n\nPL\n\nPolski opis projektu kulturalnego dla mieszkańców pogranicza.\n\n"
        "DE\n\nDeutsche Beschreibung des Kulturprojekts für die Grenzregion."
    )
    result = structure_description(text)
    assert [b.text for b in result.blocks] == [
        "Wydarzenie w ramach jubileuszu.",
        "Polski opis projektu kulturalnego dla mieszkańców pogranicza.",
    ]


def test_repeated_paragraph_is_dropped():
    paragraph = "Brytyjski piosenkarz Ola Onabulé jest jednym z najwybitniejszych wokalistów naszych czasów."
    result = structure_description(f"{paragraph}\n\nSzczegółowy opis\n\n{paragraph}")
    assert [b.text for b in result.blocks] == [paragraph]

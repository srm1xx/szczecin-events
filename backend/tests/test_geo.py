import pytest

from app.geo import street_query


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("ul. Małopolska 48", "48 Małopolska"),
        ("Wały Chrobrego 3", "3 Wały Chrobrego"),
        ("plac św. św. Piotra i Pawła 4/5", "4 plac Świętych Piotra i Pawła"),
        ("pl. Żołnierza Polskiego 2", "2 Plac Żołnierza Polskiego"),
        ("Taras zamkowy", "Taras zamkowy"),
    ],
)
def test_street_query(address: str, expected: str) -> None:
    assert street_query(address) == expected

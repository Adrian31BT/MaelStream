import pytest

from maelstream_engine.core.timeparse import format_time, parse_time


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("90", 90),
        ("0", 0),
        ("1:30", 90),
        ("01:02:03", 3723),
        ("1:02:03.5", 3723.5),
        ("  45.25 ", 45.25),
        ("0:00:07", 7),
    ],
)
def test_parse_time(text: str, expected: float) -> None:
    assert parse_time(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "abc", "1:2:3:4", "-5", "1:75", "10:99:00", "1:xx"])
def test_parse_time_rejects_invalid(text: str) -> None:
    with pytest.raises(ValueError):
        parse_time(text)


@pytest.mark.parametrize(
    ("seconds", "expected"), [(0, "0:00"), (65, "1:05"), (3600, "1:00:00"), (3723, "1:02:03")]
)
def test_format_time(seconds: float, expected: str) -> None:
    assert format_time(seconds) == expected

from datetime import date

import pytest

from atillai_study_planner.fa import (
    fa_digits,
    fa_number,
    gregorian_to_jalali,
    jalali_str,
    parse_int,
)


def test_fa_digits():
    assert fa_digits(1405) == "۱۴۰۵"
    assert fa_digits("روز 12") == "روز ۱۲"


def test_fa_number_grouping():
    assert fa_number(1234567) == "۱٬۲۳۴٬۵۶۷"
    assert fa_number(98.5, decimals=1) == "۹۸٫۵"


@pytest.mark.parametrize(
    "raw,expected",
    [("42", 42), ("۴۲", 42), ("٤٢", 42), ("۱۲٬۳۴۵", 12345), (" 7 ", 7), (9, 9)],
)
def test_parse_int(raw, expected):
    assert parse_int(raw) == expected


def test_parse_int_rejects_garbage():
    with pytest.raises(ValueError):
        parse_int("دوازده")


@pytest.mark.parametrize(
    "gregorian,jalali",
    [
        (date(2024, 3, 20), (1403, 1, 1)),
        (date(2025, 3, 21), (1404, 1, 1)),
        (date(2026, 3, 21), (1405, 1, 1)),
        (date(2026, 12, 11), (1405, 9, 20)),
        (date(2025, 1, 1), (1403, 10, 12)),
    ],
)
def test_gregorian_to_jalali(gregorian, jalali):
    assert gregorian_to_jalali(gregorian) == jalali


def test_jalali_str():
    assert jalali_str(date(2026, 12, 11)) == "۲۰ آذر ۱۴۰۵"

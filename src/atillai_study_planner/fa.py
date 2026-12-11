"""Persian text helpers: digits, number formatting/parsing, Jalali dates.

Pure standard library. All functions are deterministic and unit-tested.
"""
from __future__ import annotations

import re
from datetime import date

_FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_FA = str.maketrans("0123456789", _FA_DIGITS)
_TO_EN = str.maketrans(_FA_DIGITS + _AR_DIGITS, "0123456789" * 2)

MONTHS_FA = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]


def fa_digits(value: object) -> str:
    """Convert ASCII digits in ``value`` to Persian digits."""
    return str(value).translate(_TO_FA)


def en_digits(value: object) -> str:
    """Convert Persian/Arabic-Indic digits in ``value`` to ASCII digits."""
    return str(value).translate(_TO_EN)


def fa_number(value: float | int, decimals: int = 0) -> str:
    """Format a number with Persian digits and ٬ thousands separator."""
    text = f"{value:,.{decimals}f}"
    return fa_digits(text.replace(",", "٬").replace(".", "٫"))


def parse_int(value: str | int) -> int:
    """Parse an integer written with Persian, Arabic or ASCII digits.

    Thousands separators (٬ ,) and surrounding whitespace are ignored.
    Raises ``ValueError`` for anything that is not a plain integer.
    """
    if isinstance(value, int):
        return value
    cleaned = en_digits(str(value)).replace("٬", "").replace(",", "").strip()
    if not re.fullmatch(r"[+-]?\d+", cleaned):
        raise ValueError(f"عدد معتبر نیست: {value!r}")
    return int(cleaned)


def _div(a: int, b: int) -> int:
    return a // b if a >= 0 else -((-a) // b)


def _mod(a: int, b: int) -> int:
    return a - _div(a, b) * b


# Jalali leap-year break points (standard jalaali algorithm).
_BREAKS = [
    -61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
    1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178,
]


def _jal_cal(jy: int) -> tuple[int, int, int]:
    """Return (leap, gregorian_year, march_day_of_farvardin_1) for Jalali year."""
    bl = len(_BREAKS)
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    jump = 0
    for i in range(1, bl):
        jm = _BREAKS[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return leap, gy, march


def gregorian_to_jalali(d: date) -> tuple[int, int, int]:
    """Convert a Gregorian ``date`` to (jalali_year, month, day)."""
    gy, gm, gd = d.year, d.month, d.day
    jy = gy - 621
    leap, _, march = _jal_cal(jy)
    # Days since Farvardin 1 of jy.
    g_days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    day_of_year = g_days[gm - 1] + gd
    if gm > 2 and ((gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0):
        day_of_year += 1
    # Farvardin 1 falls on March `march`; its day-of-year:
    farvardin1_doy = 59 + march + (1 if ((gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0) else 0)
    k = day_of_year - farvardin1_doy
    if k >= 0:
        if k <= 185:
            return jy, 1 + k // 31, k % 31 + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + k // 30, k % 30 + 1


def jalali_str(d: date) -> str:
    """e.g. ``۲۰ آذر ۱۴۰۵`` for 2026-12-11."""
    jy, jm, jd = gregorian_to_jalali(d)
    return f"{fa_digits(jd)} {MONTHS_FA[jm - 1]} {fa_digits(jy)}"

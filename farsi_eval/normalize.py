"""Persian text normalization.

Model answers arrive in many surface forms: Arabic-script variants of the
same letter (ي/ی, ك/ک), Persian or Arabic-Indic digits, optional diacritics,
tatweel stretching, and inconsistent zero-width non-joiner (ZWNJ) usage.
Scoring must compare meaning-bearing text, not these accidents, so every
comparison in FarsiEval passes through :func:`normalize` first.
"""

from __future__ import annotations

import re
import unicodedata

# Arabic-script letter variants mapped to their Persian canonical forms.
_CHAR_MAP: dict[str, str] = {
    "ي": "ی",  # Arabic yeh -> Persian yeh
    "ى": "ی",  # alef maksura -> Persian yeh
    "ك": "ک",  # Arabic kaf -> Persian kaf
    "ة": "ه",  # teh marbuta -> heh
    "ؤ": "و",  # waw with hamza -> waw
    "إ": "ا",
    "أ": "ا",
    "ٱ": "ا",
    "ۀ": "ه",
    "ةٔ": "ه",
}

# Persian (۰-۹) and Arabic-Indic (٠-٩) digits mapped to ASCII digits.
_DIGIT_MAP: dict[str, str] = {}
for _i in range(10):
    _DIGIT_MAP[chr(0x06F0 + _i)] = str(_i)
    _DIGIT_MAP[chr(0x0660 + _i)] = str(_i)

# Diacritics (harakat), superscript alef, and tatweel carry no lexical
# distinction for evaluation answers and are removed.
_STRIP_RE = re.compile(r"[ً-ٰٟـ]")

# Arabic thousands separator and decimal separator.
_SEPARATOR_MAP = {"٬": "", "٫": ".", "،": ",", "؛": ";"}

_PUNCT_RE = re.compile(r"[«»\"'“”‘’()\[\]{}<>|/\\_~`]+")
_SPACE_RE = re.compile(r"\s+")

ZWNJ = "\u200c"


def normalize(text: str, *, keep_zwnj: bool = False) -> str:
    """Return a canonical form of ``text`` for comparison.

    Steps: Unicode NFC, Arabic/Persian letter unification, digit
    unification, diacritic and tatweel removal, punctuation removal,
    ZWNJ handling, whitespace collapsing, and Latin lower-casing.

    By default ZWNJ is treated as a word boundary equivalent to a space,
    so «می‌شود» and «می شود» compare equal. Pass ``keep_zwnj=True`` when a
    task is specifically about correct ZWNJ usage.
    """
    if not isinstance(text, str):
        raise TypeError(f"normalize expects str, got {type(text).__name__}")
    out = unicodedata.normalize("NFC", text)
    for src, dst in _CHAR_MAP.items():
        out = out.replace(src, dst)
    for src, dst in _DIGIT_MAP.items():
        out = out.replace(src, dst)
    for src, dst in _SEPARATOR_MAP.items():
        out = out.replace(src, dst)
    out = _STRIP_RE.sub("", out)
    if not keep_zwnj:
        out = out.replace(ZWNJ, " ")
    out = _PUNCT_RE.sub(" ", out)
    out = re.sub(r"(?<!\d)[.!?؟:;]+|[.!?؟:;]+(?!\d)", " ", out)
    out = out.replace(ZWNJ, " " if not keep_zwnj else ZWNJ)
    out = _SPACE_RE.sub(" ", out).strip()
    return out.lower()


def normalize_digits(text: str) -> str:
    """Convert Persian/Arabic-Indic digits in ``text`` to ASCII digits."""
    for src, dst in _DIGIT_MAP.items():
        text = text.replace(src, dst)
    return text


def extract_numbers(text: str) -> list[float]:
    """Extract every number (Persian or Latin digits) from ``text``.

    Handles thousands separators and a leading minus sign. Returns floats
    in order of appearance; integers are returned as ``float`` values such
    as ``42.0``.
    """
    cleaned = normalize_digits(text).replace("٬", "").replace(",", "")
    cleaned = cleaned.replace("٫", ".").replace("−", "-")
    return [float(m) for m in re.findall(r"-?\d+(?:\.\d+)?", cleaned)]

# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The materials a free geological text names (``config/defaults/materials.yaml``), in the
order it names them, and how easily that ground gives water.

- The text is read in capitals without accents. Some MAGNA sheets were typed in the DOS code
  page 850 and are served as if in Windows-1252 ("CALCµREAS"): those letters are put back.
- A text with none of the words has no material and no class: unknown, never a guess.
"""

import re
import unicodedata

from subphora.config.materials import Material, MaterialsSettings

# The letters a Spanish text may hold as they are; another one above ASCII is a DOS letter.
_SPANISH = frozenset("áéíóúüñÁÉÍÓÚÜÑçÇ¿ºª«»·°\u2013\u2014\u2018\u2019\u201c\u201d\u2026")


def _dos_letter(letter: str) -> str:
    if letter.isascii() or letter in _SPANISH:
        return letter
    for encoding in ("cp1252", "latin-1"):
        try:
            return letter.encode(encoding).decode("cp850")
        except UnicodeEncodeError:
            continue
    return letter


def repaired(text: str) -> str:
    """The text with its DOS letters put back."""
    return "".join(map(_dos_letter, text))


def plain(text: str) -> str:
    """The text in capitals, its DOS letters put back and its accents removed."""
    letters = unicodedata.normalize("NFD", repaired(text).upper())
    return "".join(c for c in letters if not unicodedata.combining(c))


def materials_in(text: str | None, settings: MaterialsSettings) -> tuple[Material, ...]:
    """Every material the text names, each once, in the order of its first mention."""
    if not text:
        return ()
    searched = plain(text)
    found: list[tuple[int, int, Material]] = []
    for order, material in enumerate(settings.materials):
        starts = [m.start() for w in material.words if (m := re.search(w, searched))]
        if starts:
            found.append((min(starts), order, material))
    return tuple(material for _, _, material in sorted(found, key=lambda f: f[:2]))


def water_class(text: str | None, settings: MaterialsSettings) -> float | None:
    """How easily the ground of the text gives water (0-1); None when it names nothing."""
    materials = materials_in(text, settings)
    if not materials:
        return None
    weights = [settings.next_weight**place for place in range(len(materials))]
    total = sum(w * m.water_class for w, m in zip(weights, materials, strict=True))
    return total / sum(weights)

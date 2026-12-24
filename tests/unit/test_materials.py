# Copyright (c) 2026 Almoon-D. All rights reserved.
"""The materials a geological text names: order, spelling, and never a guess."""

import pytest
from pydantic import ValidationError

from subphora.config import load_settings
from subphora.config.materials import Material, MaterialsSettings
from subphora.model.materials import materials_in, plain, repaired, water_class

SETTINGS = load_settings().materials


def ids(text: str | None) -> list[str]:
    return [m.id for m in materials_in(text, SETTINGS)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Texts of MAGNA 1:50,000, as its service writes them.
        ("Arenas, arcillas y cantos calcáreos (TERRAZA)", ["sand", "clay", "gravel", "alluvium"]),
        ("CONGLOMERADOS Y ARENAS (TERRAZAS)", ["conglomerate", "sand", "alluvium"]),
        ("ARCILLAS; ARENISCAS Y YESOS", ["clay", "sandstone", "gypsum_salt"]),
        ("PIZARRAS Y GRAUWACAS CON METAMORFISMO DE CONTACTO", ["slate_schist", "quartzite"]),
        ("DOLOMIAS.", ["dolomite"]),
        ("Margas arenosas", ["marl"]),
        # Typed in the DOS code page 850, served as Windows-1252.
        ("COSTRAS CALCµREAS", ["calcrete"]),
        ("Calizas y dolom¡as", ["limestone", "dolomite"]),
    ],
)
def test_materials_in_the_order_of_the_text(text: str, expected: list[str]) -> None:
    assert ids(text) == expected


@pytest.mark.parametrize("text", [None, "", " ", "FACIES DE METAMORFISMO DE CONTACTO"])
def test_a_text_that_names_nothing_has_no_material_and_no_class(text: str | None) -> None:
    assert ids(text) == []
    assert water_class(text, SETTINGS) is None


def test_dos_letters_are_put_back_and_spanish_ones_kept() -> None:
    assert plain("CALCµREAS") == "CALCAREAS"
    assert plain("volcánica, éxito, Ñ") == "VOLCANICA, EXITO, N"
    assert repaired("Calizas marr¢n y cálcareas") == "Calizas marrón y cálcareas"
    # A letter of neither page stays as it is.
    assert plain("Ω") == "Ω"


def test_the_first_material_weighs_most() -> None:
    gravel_first = water_class("Gravas y arcillas", SETTINGS)
    clay_first = water_class("Arcillas y gravas", SETTINGS)
    assert gravel_first is not None
    assert clay_first is not None
    assert gravel_first == pytest.approx((0.9 + 0.5 * 0.1) / 1.5)
    assert clay_first < gravel_first


def test_the_table_refuses_a_bad_word_and_a_repeated_material() -> None:
    clay = {"id": "clay", "kind": "material", "water_class": 0.1, "words": ["ARCILLA"]}
    with pytest.raises(ValidationError, match="regular expression"):
        Material.model_validate({**clay, "words": ["("]})
    with pytest.raises(ValidationError, match="listed once"):
        MaterialsSettings.model_validate({"materials": [clay, clay], "next_weight": 0.5})

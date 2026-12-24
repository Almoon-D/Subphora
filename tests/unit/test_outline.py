# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Whether a point belongs to an area's outline (decision 0055): inside a part and none of
its holes, or within the margin of an edge; and each part's own area."""

import pytest

from subphora.geo.outline import belongs, polygon_area

# A 100 m square with a 40 m hole, and another square 200 m east of it.
FIRST = {
    "type": "Polygon",
    "coordinates": [
        [[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]],
        [[30, 30], [70, 30], [70, 70], [30, 70], [30, 30]],
    ],
}
SECOND = {
    "type": "Polygon",
    "coordinates": [[[300, 0], [400, 0], [400, 100], [300, 100], [300, 0]]],
}


@pytest.mark.parametrize(
    ("x", "y", "inside"),
    [
        (10, 10, True),
        (350, 50, True),
        (200, 50, False),  # between the two parts: inside the box, on neither
        (50, 50, False),  # in the hole, 20 m from its edge
        (65, 50, True),  # in the hole, 5 m from its edge
        (110, 50, True),  # exactly at the margin
        (111, 50, False),
        (107, 107, True),  # 9.9 m from the corner
        (108, 108, False),  # 11.3 m from it
    ],
)
def test_a_point_belongs_inside_or_within_the_margin(x: float, y: float, inside: bool) -> None:
    assert belongs(x, y, [FIRST, SECOND], 10) is inside


def test_without_a_margin_only_the_inside_belongs() -> None:
    assert belongs(99, 50, [FIRST], 0)
    assert not belongs(101, 50, [FIRST], 0)


def test_a_part_has_its_own_area_less_its_holes() -> None:
    assert polygon_area(FIRST["coordinates"]) == 100 * 100 - 40 * 40
    assert polygon_area([ring[::-1] for ring in SECOND["coordinates"]]) == 100 * 100

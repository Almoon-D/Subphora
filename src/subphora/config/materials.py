# Copyright (c) 2026 Almoon-D. All rights reserved.
"""Schema of ``config/defaults/materials.yaml``: the materials a geological text names."""

import re
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from subphora.config.base import Section


class Material(Section):
    id: str = Field(pattern=r"^[a-z]+(_[a-z]+)*$")
    kind: Literal["material", "deposit"]
    water_class: float = Field(ge=0, le=1)
    words: list[str] = Field(min_length=1)

    @field_validator("words")
    @classmethod
    def _compile(cls, words: list[str]) -> list[str]:
        for word in words:
            try:
                re.compile(word)
            except re.error as exc:
                raise ValueError(f"{word!r} is not a regular expression: {exc}") from exc
        return words


class MaterialsSettings(Section):
    materials: list[Material] = Field(min_length=1)
    next_weight: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def _unique(self) -> Self:
        ids = [m.id for m in self.materials]
        if len(set(ids)) != len(ids):
            raise ValueError("materials: each id is listed once")
        return self

"""Declarative layout model for certificate templates.

A template's visual layout is *data*, not code. These Pydantic models describe
the structure of ``template.json``: a canvas, a background, font declarations,
and an ordered list of drawable elements. The rendering engine
(``engine.py``) walks these elements; it contains no hardcoded strings,
positions, or fonts.

Coordinate system
-----------------
Positions are expressed in **pixels relative to the background image's native
resolution** (e.g. 2092x1449). This mirrors the original script and lets you
measure element positions directly on the PNG in an image editor. The engine
converts pixels to PDF points at render time via :class:`CanvasSpec`.
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class Align(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class TextTransform(str, Enum):
    NONE = "none"
    UPPER = "upper"
    LOWER = "lower"
    TITLE = "title"

    def apply(self, text: str) -> str:
        if self is TextTransform.UPPER:
            return text.upper()
        if self is TextTransform.LOWER:
            return text.lower()
        if self is TextTransform.TITLE:
            return text.title()
        return text


class FontSpec(BaseModel):
    """Maps a logical font name to a TTF file (relative to the template dir)."""

    model_config = ConfigDict(extra="forbid")

    name: str
    file: str


class CanvasSpec(BaseModel):
    """Design surface. Defines px->pt conversion for the whole template."""

    model_config = ConfigDict(extra="forbid")

    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    # PDF page width in millimetres; height is derived from the aspect ratio.
    pdf_width_mm: float = Field(default=297.0, gt=0)


class _BaseElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str


class TextElement(_BaseElement):
    """A single line of text.

    Supports ``{placeholder}`` substitution, per-element ``transform``,
    inline ``**bold**`` segments, letter spacing and alignment. ``x_px`` is the
    anchor point interpreted according to ``align`` (left edge / centre /
    right edge). ``bold_font`` is used for ``**bold**`` runs; if omitted the
    base ``font`` is reused.
    """

    type: Literal["text"] = "text"
    text: str
    font: str
    bold_font: str | None = None
    font_size_px: float = Field(gt=0)
    color: str = "#000000"
    align: Align = Align.CENTER
    x_px: float = 0.0
    y_px: float
    letter_spacing_px: float = 0.0
    transform: TextTransform = TextTransform.NONE


class ParagraphElement(_BaseElement):
    """Word-wrapped, multi-line text block.

    Replaces the original script's brittle hand-split ``draw_mixed_centred``
    calls. Supports ``{placeholder}`` substitution, inline ``**bold**`` runs,
    automatic wrapping at ``max_width_px`` and explicit ``\\n`` line breaks.
    """

    type: Literal["paragraph"] = "paragraph"
    text: str
    font: str
    bold_font: str | None = None
    font_size_px: float = Field(gt=0)
    color: str = "#000000"
    align: Align = Align.CENTER
    x_px: float = 0.0
    y_px: float
    max_width_px: float = Field(gt=0)
    line_gap_px: float = Field(default=0.0, ge=0)


class LineElement(_BaseElement):
    """A straight rule (e.g. the underline beneath the name)."""

    type: Literal["line"] = "line"
    x1_px: float
    x2_px: float
    y_px: float
    color: str = "#000000"
    width_px: float = Field(default=1.0, gt=0)


# Discriminated union: the "type" field selects the concrete model.
Element = Annotated[
    Union[TextElement, ParagraphElement, LineElement],
    Field(discriminator="type"),
]


class Template(BaseModel):
    """A fully-parsed certificate template."""

    model_config = ConfigDict(extra="forbid")

    name: str
    background: str
    canvas: CanvasSpec
    fonts: list[FontSpec] = Field(default_factory=list)
    elements: list[Element] = Field(default_factory=list)

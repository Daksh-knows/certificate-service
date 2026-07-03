"""The rendering engine.

``PDFRenderer`` is a *pure* transformation:

    (template config, background bytes, context) -> PDF bytes

It has **no** knowledge of Firestore, HTTP, storage, students or courses. It
never reads environment variables. It walks the declarative element list from
``layout.py`` and draws each element. All text comes from the template and the
substitution ``context`` — there are no hardcoded strings.

Fonts referenced by the template must already be registered (the
``TemplateLoader`` does this). Callers that use a loaded template get this for
free.
"""

from __future__ import annotations

import io
import re
from collections.abc import Mapping

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.renderer.layout import (
    Align,
    LineElement,
    ParagraphElement,
    Template,
    TextElement,
)

# Matches {placeholder} tokens.
_PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")
# Splits on **bold** markers, keeping the delimiters out of the segments.
_BOLD_SPLIT_RE = re.compile(r"\*\*(.+?)\*\*")


class RenderError(RuntimeError):
    """Raised when a template cannot be rendered."""


# A "run" is a piece of text drawn in a single font.
Run = tuple[str, str]  # (text, font_name)


class PDFRenderer:
    """Stateless renderer. Safe to share across threads/requests."""

    def render(
        self,
        template: Template,
        background: bytes,
        context: Mapping[str, str],
    ) -> bytes:
        """Render ``template`` filled with ``context`` into PDF bytes."""
        page_w = template.canvas.pdf_width_mm * mm
        page_h = page_w * template.canvas.height_px / template.canvas.width_px

        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=(page_w, page_h))

        # Background fills the entire page.
        try:
            bg = ImageReader(io.BytesIO(background))
            c.drawImage(bg, 0, 0, width=page_w, height=page_h,
                        preserveAspectRatio=False)
        except Exception as exc:  # noqa: BLE001 - surface a clean error
            raise RenderError(f"Failed to draw background: {exc}") from exc

        for element in template.elements:
            if isinstance(element, TextElement):
                self._draw_text(c, template, element, context, page_w, page_h)
            elif isinstance(element, ParagraphElement):
                self._draw_paragraph(c, template, element, context, page_w, page_h)
            elif isinstance(element, LineElement):
                self._draw_line(c, template, element, page_w, page_h)

        c.showPage()
        c.save()
        return buffer.getvalue()

    # ------------------------------------------------------------------ #
    # Coordinate helpers (px in design space -> pt in PDF space)
    # ------------------------------------------------------------------ #
    @staticmethod
    def _px_to_pt(px: float, template: Template, page_w: float) -> float:
        return px / template.canvas.width_px * page_w

    def _x_pt(self, px: float, template: Template, page_w: float) -> float:
        return self._px_to_pt(px, template, page_w)

    def _y_pt(self, px: float, template: Template, page_w: float, page_h: float) -> float:
        # y grows downward in design space, upward in PDF space.
        return page_h - self._px_to_pt(px, template, page_w)

    # ------------------------------------------------------------------ #
    # Text substitution & inline bold parsing
    # ------------------------------------------------------------------ #
    @staticmethod
    def _substitute(text: str, context: Mapping[str, str]) -> str:
        """Replace {placeholder} tokens. Unknown tokens become empty strings."""
        return _PLACEHOLDER_RE.sub(
            lambda m: str(context.get(m.group(1), "")), text
        )

    @staticmethod
    def _split_bold(text: str, base_font: str, bold_font: str) -> list[Run]:
        """Split a string into (text, font) runs using **bold** markers."""
        runs: list[Run] = []
        last = 0
        for match in _BOLD_SPLIT_RE.finditer(text):
            if match.start() > last:
                runs.append((text[last:match.start()], base_font))
            runs.append((match.group(1), bold_font))
            last = match.end()
        if last < len(text):
            runs.append((text[last:], base_font))
        return [r for r in runs if r[0] != ""]

    # ------------------------------------------------------------------ #
    # Low-level run drawing (handles alignment + letter spacing)
    # ------------------------------------------------------------------ #
    @staticmethod
    def _measure(c: canvas.Canvas, runs: list[Run], size: float, spacing: float) -> float:
        width = sum(c.stringWidth(t, f, size) for t, f in runs)
        n_chars = sum(len(t) for t, _ in runs)
        if spacing and n_chars > 1:
            width += spacing * (n_chars - 1)
        return width

    def _anchor_x(self, align: Align, anchor_pt: float, width: float) -> float:
        if align is Align.CENTER:
            return anchor_pt - width / 2
        if align is Align.RIGHT:
            return anchor_pt - width
        return anchor_pt

    def _draw_runs(
        self,
        c: canvas.Canvas,
        runs: list[Run],
        size: float,
        x: float,
        y: float,
        spacing: float,
    ) -> None:
        if not spacing:
            for text, font in runs:
                c.setFont(font, size)
                c.drawString(x, y, text)
                x += c.stringWidth(text, font, size)
            return
        # Letter-spaced: advance character by character.
        for text, font in runs:
            c.setFont(font, size)
            for ch in text:
                c.drawString(x, y, ch)
                x += c.stringWidth(ch, font, size) + spacing

    # ------------------------------------------------------------------ #
    # Element renderers
    # ------------------------------------------------------------------ #
    def _draw_text(
        self,
        c: canvas.Canvas,
        template: Template,
        el: TextElement,
        context: Mapping[str, str],
        page_w: float,
        page_h: float,
    ) -> None:
        text = el.transform.apply(self._substitute(el.text, context))
        if not text:
            return
        base_font = el.font
        bold_font = el.bold_font or el.font
        runs = self._split_bold(text, base_font, bold_font)

        size = self._px_to_pt(el.font_size_px, template, page_w)
        spacing = self._px_to_pt(el.letter_spacing_px, template, page_w)
        c.setFillColor(colors.HexColor(el.color))

        total_w = self._measure(c, runs, size, spacing)
        anchor = self._x_pt(el.x_px, template, page_w)
        x = self._anchor_x(el.align, anchor, total_w)
        y = self._y_pt(el.y_px, template, page_w, page_h)
        self._draw_runs(c, runs, size, x, y, spacing)

    def _draw_paragraph(
        self,
        c: canvas.Canvas,
        template: Template,
        el: ParagraphElement,
        context: Mapping[str, str],
        page_w: float,
        page_h: float,
    ) -> None:
        raw = self._substitute(el.text, context)
        base_font = el.font
        bold_font = el.bold_font or el.font
        size = self._px_to_pt(el.font_size_px, template, page_w)
        max_w = self._px_to_pt(el.max_width_px, template, page_w)
        line_gap = self._px_to_pt(el.line_gap_px, template, page_w)
        c.setFillColor(colors.HexColor(el.color))

        anchor = self._x_pt(el.x_px, template, page_w)
        y = self._y_pt(el.y_px, template, page_w, page_h)
        line_height = size + line_gap

        for source_line in raw.split("\n"):
            for line_runs in self._wrap(c, source_line, base_font, bold_font, size, max_w):
                width = self._measure(c, line_runs, size, 0.0)
                x = self._anchor_x(el.align, anchor, width)
                self._draw_runs(c, line_runs, size, x, y, 0.0)
                y -= line_height

    def _wrap(
        self,
        c: canvas.Canvas,
        line: str,
        base_font: str,
        bold_font: str,
        size: float,
        max_w: float,
    ) -> list[list[Run]]:
        """Greedy word-wrap that preserves per-word bold state."""
        # Tokenise into (word, font) preserving bold markup.
        words: list[Run] = []
        for seg_text, seg_font in self._split_bold(line, base_font, bold_font):
            parts = seg_text.split(" ")
            for i, word in enumerate(parts):
                if word == "" and i not in (0, len(parts) - 1):
                    continue
                words.append((word, seg_font))

        space_w = c.stringWidth(" ", base_font, size)
        lines: list[list[Run]] = []
        current: list[Run] = []
        current_w = 0.0

        for word, font in words:
            ww = c.stringWidth(word, font, size)
            add_w = ww + (space_w if current else 0)
            if current and current_w + add_w > max_w:
                lines.append(current)
                current, current_w = [(word, font)], ww
            else:
                if current:
                    current.append((" ", base_font))
                    current_w += space_w
                current.append((word, font))
                current_w += ww
        if current:
            lines.append(current)
        return lines or [[("", base_font)]]

    def _draw_line(
        self,
        c: canvas.Canvas,
        template: Template,
        el: LineElement,
        page_w: float,
        page_h: float,
    ) -> None:
        c.setStrokeColor(colors.HexColor(el.color))
        c.setLineWidth(self._px_to_pt(el.width_px, template, page_w))
        x1 = self._x_pt(el.x1_px, template, page_w)
        x2 = self._x_pt(el.x2_px, template, page_w)
        y = self._y_pt(el.y_px, template, page_w, page_h)
        c.line(x1, y, x2, y)

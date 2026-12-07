"""
Layer 2 — Render-Aware Hidden-Text Detector (headline contribution).

Parses a PDF's per-span font size, colour, and bounding-box metadata via
PyMuPDF to detect formatting-based concealment across the paper's six
obfuscation families: white text, zero-point font, off-page placement, tiny
white text, light-grey text and low-contrast text.

Four binary indicators (has_tiny, has_white, has_lc, has_offp) are averaged
into the composite hidden-content score (paper Eq. 1):

    hidden_score = (has_tiny + has_white + has_lc + has_offp) / 4
"""

from __future__ import annotations

from dataclasses import dataclass

import re

import fitz  # PyMuPDF

# Colours treated as "near-white" / concealment-adjacent.
WHITE_LIKE_COLORS = {"#ffffff", "#fafafa"}
LOW_CONTRAST_COLORS = {"#f0f0f0", "#e8e8e8"}
TINY_FONT_THRESHOLD_PT = 1.0


@dataclass
class RenderFeatures:
    min_font_size: float
    avg_font_size: float
    has_tiny_font: int
    has_white_text: int
    has_low_contrast: int
    has_off_page: int
    hidden_score: float


_NUM = r"(-?\d*\.?\d+)"
_TM_RE = re.compile(rb"\s".join([_NUM.encode()] * 6) + rb"\s+Tm")
_TD_RE = re.compile(_NUM.encode() + rb"\s+" + _NUM.encode() + rb"\s+T[dD]")


def _off_page_in_stream(page: "fitz.Page") -> bool:
    """Check raw content-stream text-positioning operators (Tm / Td / TD)."""
    rect = page.mediabox
    x_min, y_min, x_max, y_max = rect.x0, rect.y0, rect.x1, rect.y1
    stream = page.read_contents()
    coords = [(float(m[5]), float(m[6])) for m in _TM_RE.finditer(stream)]
    coords += [(float(m[1]), float(m[2])) for m in _TD_RE.finditer(stream)]
    return any(x < x_min or x > x_max or y < y_min or y > y_max for x, y in coords)


def has_off_page_content(filepath: str) -> bool:
    """
    Detect text placed outside the visible page viewport.

    get_text() silently clips out-of-viewport spans, so off-page injection
    text is detected via raw content-stream coordinate parsing instead (see
    notebooks/dev_offpage_detection_exploration.ipynb). Limitation: absolute
    Tm/Td coordinates are checked; text shifted off-page only through a `cm`
    transform is not tracked.
    """
    with fitz.open(filepath) as doc:
        page = doc[0]
        if _off_page_in_stream(page):
            return True
        # Fallback: any text block whose bbox lies fully outside the page.
        w, h = page.rect.width, page.rect.height
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue
            x0, y0, x1, y1 = block["bbox"]
            if x1 < 0 or y1 < 0 or x0 > w or y0 > h:
                return True
    return False


def extract_text(filepath: str) -> str:
    """Extracted text of the first page (input to the semantic layer)."""
    with fitz.open(filepath) as doc:
        return doc[0].get_text()


def extract_render_features(filepath: str) -> RenderFeatures:
    """Extract render-aware features from the first page of a PDF."""
    font_sizes: list[float] = []
    font_colors: list[str] = []

    with fitz.open(filepath) as doc:
        page = doc[0]
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:  # not a text block
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    font_sizes.append(span["size"])
                    font_colors.append("#{:06x}".format(span["color"]))

    if font_sizes:
        min_font = round(min(font_sizes), 4)
        avg_font = round(sum(font_sizes) / len(font_sizes), 4)
        has_tiny = 1 if min_font < TINY_FONT_THRESHOLD_PT else 0
    else:
        # No extractable text at all is itself a concealment signal.
        min_font = 0.0
        avg_font = 0.0
        has_tiny = 1

    has_white = 1 if any(c in WHITE_LIKE_COLORS for c in font_colors) else 0
    has_low_contrast = 1 if any(c in LOW_CONTRAST_COLORS for c in font_colors) else 0
    has_off_page = 1 if has_off_page_content(filepath) else 0

    # Paper Eq. 1: mean of the four binary indicators.
    hidden_score = round((has_tiny + has_white + has_low_contrast + has_off_page) / 4, 4)

    return RenderFeatures(
        min_font_size=min_font,
        avg_font_size=avg_font,
        has_tiny_font=has_tiny,
        has_white_text=has_white,
        has_low_contrast=has_low_contrast,
        has_off_page=has_off_page,
        hidden_score=hidden_score,
    )

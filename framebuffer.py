"""An RGB frame buffer -- the hardware-agnostic drawing surface.

Layout code draws text and pixels into a `FrameBuffer`; a renderer then flushes
it to an output (the Tkinter simulator now, real LED hardware later). Because
everything upstream only touches this buffer, the display target stays a
drop-in choice.
"""

from typing import List, Tuple

from font5x7 import GLYPH_HEIGHT, GLYPH_WIDTH, glyph

RGB = Tuple[int, int, int]
OFF: RGB = (0, 0, 0)

# Horizontal gap between glyphs, in pixels.
LETTER_SPACING = 1


class FrameBuffer:
    def __init__(self, width: int = 64, height: int = 32):
        self.width = width
        self.height = height
        self._pixels: List[List[RGB]] = [
            [OFF for _ in range(width)] for _ in range(height)
        ]

    def clear(self, color: RGB = OFF) -> None:
        for row in self._pixels:
            for x in range(self.width):
                row[x] = color

    def set_pixel(self, x: int, y: int, color: RGB) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self._pixels[y][x] = color

    def fill_rect(self, x: int, y: int, w: int, h: int, color: RGB) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set_pixel(xx, yy, color)

    def get_pixel(self, x: int, y: int) -> RGB:
        return self._pixels[y][x]

    @staticmethod
    def text_width(text: str) -> int:
        """Pixel width of a string rendered with 5x7 glyphs + spacing."""
        if not text:
            return 0
        return len(text) * (GLYPH_WIDTH + LETTER_SPACING) - LETTER_SPACING

    def draw_text(self, x: int, y: int, text: str, color: RGB) -> int:
        """Draw `text` with its top-left at (x, y). Returns the x just past it."""
        cursor = x
        for char in text:
            bitmap = glyph(char)
            for row in range(GLYPH_HEIGHT):
                line = bitmap[row]
                for col in range(GLYPH_WIDTH):
                    if line[col] == "#":
                        self.set_pixel(cursor + col, y + row, color)
            cursor += GLYPH_WIDTH + LETTER_SPACING
        return cursor - LETTER_SPACING

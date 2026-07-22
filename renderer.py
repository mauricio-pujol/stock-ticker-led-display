"""Renderers turn a FrameBuffer into a visible display.

`SimulatorRenderer` draws the buffer as a grid of round "LED" dots in a Tkinter
canvas, previewing whatever RGB matrix is chosen later. Any real hardware
renderer (HUB75 on a Pi, an ESP32 over WiFi, ...) just needs to implement the
same `render(fb)` contract, so the hardware choice stays a drop-in swap.
"""

import tkinter as tk

from framebuffer import FrameBuffer

# Pixels per LED in the simulator, and the gap inside each cell.
LED_SIZE = 10
LED_PADDING = 1
BACKGROUND = "#0a0a0a"
OFF_LED = "#161616"


def _to_hex(rgb) -> str:
    r, g, b = rgb
    return f"#{r:02x}{g:02x}{b:02x}"


class SimulatorRenderer:
    """Draws a FrameBuffer as a dot-grid LED panel in a Tkinter window."""

    def __init__(self, root: tk.Tk, width: int, height: int):
        self.width = width
        self.height = height
        canvas_w = width * LED_SIZE
        canvas_h = height * LED_SIZE
        self.canvas = tk.Canvas(
            root,
            width=canvas_w,
            height=canvas_h,
            bg=BACKGROUND,
            highlightthickness=0,
        )
        self.canvas.pack()

        # Pre-create one oval per LED; render() only recolors them.
        self._dots = [[None] * width for _ in range(height)]
        for y in range(height):
            for x in range(width):
                x0 = x * LED_SIZE + LED_PADDING
                y0 = y * LED_SIZE + LED_PADDING
                x1 = x0 + LED_SIZE - 2 * LED_PADDING
                y1 = y0 + LED_SIZE - 2 * LED_PADDING
                self._dots[y][x] = self.canvas.create_oval(
                    x0, y0, x1, y1, fill=OFF_LED, outline=""
                )

    def render(self, fb: FrameBuffer) -> None:
        for y in range(self.height):
            for x in range(self.width):
                rgb = fb.get_pixel(x, y)
                color = OFF_LED if rgb == (0, 0, 0) else _to_hex(rgb)
                self.canvas.itemconfig(self._dots[y][x], fill=color)

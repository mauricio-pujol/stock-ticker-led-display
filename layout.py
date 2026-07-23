"""Draws a RateSnapshot onto the frame buffer.

Kept in one function so the zone layout / spacing can be tuned in a single
place. Sized for a 64x32 buffer with the 5x7 font, which gives 4 lines of up to
~10 characters:

    USD/CLP           <- pair label (dim)
    952.35            <- price (hero, white)
    ▲ +3.50           <- nominal change (colored by direction)
    +0.37%     14:30  <- percent change (colored) + last-updated time (dim)
"""

from framebuffer import FrameBuffer
from font5x7 import CHAR_DOWN, CHAR_UP
from rate_source import RateSnapshot

# Colors (r, g, b).
DIM_WHITE = (90, 90, 90)
WHITE = (255, 255, 255)
GREEN = (0, 220, 0)
RED = (235, 40, 40)
FLAT = (200, 200, 200)

# Vertical position (top y) of each text line.
Y_LABEL = 0
Y_PRICE = 8
Y_CHANGE = 16
Y_FOOTER = 24

EDGE_PADDING = 1  # left/right margin for the footer line


def _centered_x(fb: FrameBuffer, text: str) -> int:
    return max(0, (fb.width - fb.text_width(text)) // 2)


def render_rate(fb: FrameBuffer, snapshot: RateSnapshot) -> None:
    fb.clear()

    direction = snapshot.direction
    if direction > 0:
        color, arrow = GREEN, CHAR_UP
    elif direction < 0:
        color, arrow = RED, CHAR_DOWN
    else:
        color, arrow = FLAT, "="

    # Line 1: currency pair label.
    label = "USD/CLP"
    fb.draw_text(_centered_x(fb, label), Y_LABEL, label, DIM_WHITE)

    # Line 2: the price -- the hero value.
    price = f"{snapshot.price:.2f}"
    fb.draw_text(_centered_x(fb, price), Y_PRICE, price, WHITE)

    # Line 3: nominal change with a direction arrow, colored.
    change = f"{arrow} {snapshot.change:+.2f}"
    fb.draw_text(_centered_x(fb, change), Y_CHANGE, change, color)

    # Line 4: percent change (colored, left) + last-updated time (dim, right).
    pct = f"{snapshot.change_pct:+.1f}%"
    fb.draw_text(EDGE_PADDING, Y_FOOTER, pct, color)

    time_text = f"{snapshot.timestamp:%H:%M}"
    time_x = max(0, fb.width - fb.text_width(time_text) - EDGE_PADDING)
    fb.draw_text(time_x, Y_FOOTER, time_text, DIM_WHITE)

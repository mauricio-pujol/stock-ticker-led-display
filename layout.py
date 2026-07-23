"""Draws a RateSnapshot onto the frame buffer.

Kept in one function so the zone layout / spacing can be tuned in a single
place. Sized for a 64x32 buffer with the 5x7 font:

    USD/CLP           <- pair label (dim)
    952.35            <- price (hero, white)
    ▲ +0.37%          <- percent change (colored by direction)
    Z-1.8      14:30  <- cheap/expensive z-score (colored) + time (dim)
    [====|== ● ====]  <- cheap<->expensive gauge (green left, red right)

The gauge is a horizontal track: cheap (negative z) on the left in green,
expensive on the right in red, a dim center tick at z=0, and a bright marker at
the current price's position.
"""

from framebuffer import FrameBuffer
from font5x7 import CHAR_DOWN, CHAR_UP
from rate_source import RateSnapshot
import indicators

# Two independent color axes keep the meaning unambiguous:
#   * GREEN / RED  -> today's direction (up / down)
#   * BLUE / ORANGE -> cheap / expensive vs history (z-score + gauge)

# Text colors (r, g, b).
LABEL = (70, 110, 150)     # steel-blue header tint
PRICE = (255, 250, 235)    # bright warm white -- the hero
TIME = (95, 95, 95)        # dim gray

# Daily direction.
GREEN = (0, 230, 80)
RED = (255, 60, 55)
FLAT = (170, 170, 170)

# Cheap -> expensive axis (blue = cheap/cold, orange-red = expensive/hot).
CATEGORY_COLORS = {
    indicators.VERY_CHEAP: (0, 190, 255),    # bright cyan-blue
    indicators.CHEAP: (0, 130, 220),         # blue
    indicators.FAIR: (150, 150, 150),        # neutral gray
    indicators.EXPENSIVE: (255, 150, 0),     # amber-orange
    indicators.VERY_EXPENSIVE: (255, 70, 0), # red-orange
    indicators.UNKNOWN: (90, 90, 90),
}

# Dim zone colors for the gauge track background (match the cheap/expensive axis).
GAUGE_CHEAP = (0, 45, 75)      # dim blue (left)
GAUGE_MID = (40, 40, 40)       # dim gray (center)
GAUGE_EXPENSIVE = (70, 40, 0)  # dim orange (right)
GAUGE_TICK = (85, 85, 85)

# Vertical position (top y) of each line, and the gauge band.
Y_LABEL = 0
Y_PRICE = 7
Y_CHANGE = 14
Y_INFO = 21
GAUGE_Y = 28
GAUGE_H = 4

EDGE_PADDING = 1


def _centered_x(fb: FrameBuffer, text: str) -> int:
    return max(0, (fb.width - fb.text_width(text)) // 2)


def _draw_gauge(fb: FrameBuffer, z: float, marker_color) -> None:
    third = fb.width // 3

    # Track background: blue (cheap) | gray | orange (expensive).
    for x in range(fb.width):
        if x < third:
            zone = GAUGE_CHEAP
        elif x < 2 * third:
            zone = GAUGE_MID
        else:
            zone = GAUGE_EXPENSIVE
        fb.set_pixel(x, GAUGE_Y + 1, zone)
        fb.set_pixel(x, GAUGE_Y + 2, zone)

    # Center reference tick (z = 0).
    fb.fill_rect(fb.width // 2, GAUGE_Y, 1, GAUGE_H, GAUGE_TICK)

    # Bright marker at the current z position (2px wide so it reads clearly).
    mx = indicators.gauge_position(z, fb.width)
    fb.fill_rect(mx, GAUGE_Y, 1, GAUGE_H, marker_color)
    if mx + 1 < fb.width:
        fb.fill_rect(mx + 1, GAUGE_Y, 1, GAUGE_H, marker_color)


def render_rate(fb: FrameBuffer, snapshot: RateSnapshot) -> None:
    fb.clear()

    direction = snapshot.direction
    if direction > 0:
        change_color, arrow = GREEN, CHAR_UP
    elif direction < 0:
        change_color, arrow = RED, CHAR_DOWN
    else:
        change_color, arrow = FLAT, "="

    # Line 1: currency pair label.
    label = "USD/CLP"
    fb.draw_text(_centered_x(fb, label), Y_LABEL, label, LABEL)

    # Line 2: the price -- the hero value.
    price = f"{snapshot.price:.2f}"
    fb.draw_text(_centered_x(fb, price), Y_PRICE, price, PRICE)

    # Line 3: percent change with a direction arrow, colored.
    change = f"{arrow} {snapshot.change_pct:+.2f}%"
    fb.draw_text(_centered_x(fb, change), Y_CHANGE, change, change_color)

    # Line 4: z-score (colored by cheap/expensive, left) + time (dim, right).
    z = snapshot.zscore
    cat = indicators.category(z)
    z_color = CATEGORY_COLORS[cat]
    z_text = f"Z{z:+.1f}" if z is not None else "Z --"
    fb.draw_text(EDGE_PADDING, Y_INFO, z_text, z_color)

    time_text = f"{snapshot.timestamp:%H:%M}"
    time_x = max(0, fb.width - fb.text_width(time_text) - EDGE_PADDING)
    fb.draw_text(time_x, Y_INFO, time_text, TIME)

    # Gauge band (only when we have a z-score).
    if z is not None:
        _draw_gauge(fb, z, z_color)

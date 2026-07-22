# USD/CLP LED Matrix Ticker

Shows the current **US dollar → Chilean peso (USD/CLP)** exchange rate on an RGB
LED matrix, updated as close to real time as the data source allows. A Python
backend fetches the rate and draws it (price, variation, and last-updated time,
color-coded green/red) onto a frame buffer; a renderer flushes that buffer to
the display.

This is an MVP rewrite of an older archived stock ticker (kept for reference in
[`legacy/`](legacy/)).

## Status

- **Data source:** [yfinance](https://pypi.org/project/yfinance/), ticker
  `USDCLP=X`. It gives intraday updates (unlike the once-a-day official rate).
  It is unofficial and can break, so all fetch logic lives in a single module
  (`rate_source.py`) that can be swapped without touching anything else.
- **Display target:** an RGB LED matrix. The controller/hardware is **not yet
  decided** (Raspberry Pi + HUB75, ESP32 over WiFi, etc. are all still open).
  For now the output is a **simulator** window that looks like an LED panel
  (a grid of colored dots), so development doesn't depend on hardware.

## How it works

```
rate_source.py   get_usd_clp() -> RateSnapshot   (the only module that knows yfinance)
poller.py        RatePoller: background thread, polls on an interval, notifies subscribers
framebuffer.py   FrameBuffer: an RGB pixel buffer with draw_text (the LED drawing surface)
font5x7.py       a compact 5x7 bitmap font for the glyphs used
layout.py        render_rate(fb, snapshot): draws label / price / variation / time
renderer.py      SimulatorRenderer: draws the buffer as a dot-grid LED panel (Tkinter)
main.py          wires poller -> layout -> renderer, owns the window + clean shutdown
```

The key design point: layout code only ever draws into a `FrameBuffer`. A
renderer turns that buffer into a real display. Today that's the Tkinter
simulator; a real panel is a drop-in renderer implementing the same
`render(fb)` contract — no changes to the backend or layout needed. That's why
the hardware choice can stay open.

## Running

Use a virtual environment so the dependencies stay isolated from your system
Python:

```bash
# create it once
python -m venv .venv

# activate it
source .venv/Scripts/activate      # Git Bash on Windows
# .venv\Scripts\Activate.ps1        # PowerShell
# source .venv/bin/activate         # macOS / Linux

pip install -r requirements.txt
python main.py
```

A window shaped like a 64×32 LED matrix opens and, within a few seconds, shows
the live USD/CLP price with a green/red variation and the update time. It
refreshes automatically. Close the window to stop.

You can also sanity-check the data source on its own:

```bash
python rate_source.py
```

## Next steps

- Add a real hardware renderer for the chosen controller (e.g. HUB75 via
  `rpi-rgb-led-matrix`, or a network renderer pushing frames to an ESP32).
- Nicer visuals, more currencies/tickers, scrolling, etc.

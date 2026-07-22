"""USD/CLP LED matrix ticker -- entry point.

Wires the background rate poller to the layout and the simulator renderer:

    RatePoller --(RateSnapshot)--> render_rate(fb) --> SimulatorRenderer.render(fb)

The poller runs on a background thread; all Tkinter work is marshalled back onto
the main thread via `root.after`, so the UI never freezes and Tk is only ever
touched from one thread.
"""

import logging
import tkinter as tk

from framebuffer import FrameBuffer
from layout import render_rate
from poller import RatePoller
from renderer import SimulatorRenderer

# Simulated panel size. Configurable -- the buffer, layout and renderer all read
# these dimensions, so a different panel is just a number change here.
MATRIX_WIDTH = 64
MATRIX_HEIGHT = 32
POLL_INTERVAL_SECONDS = 30

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    root = tk.Tk()
    root.title("USD/CLP LED Matrix")
    root.configure(bg="#0a0a0a")

    fb = FrameBuffer(MATRIX_WIDTH, MATRIX_HEIGHT)
    renderer = SimulatorRenderer(root, MATRIX_WIDTH, MATRIX_HEIGHT)
    poller = RatePoller(interval_seconds=POLL_INTERVAL_SECONDS)

    def on_snapshot(snapshot):
        # Called from the poller thread -> hop onto the Tk main thread.
        def apply():
            render_rate(fb, snapshot)
            renderer.render(fb)

        root.after(0, apply)

    poller.subscribe(on_snapshot)

    def on_close():
        poller.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    poller.start()
    try:
        root.mainloop()
    finally:
        poller.stop()


if __name__ == "__main__":
    main()

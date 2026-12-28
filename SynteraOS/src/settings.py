"""settings: SynteraOS utility."""
import tkinter as tk
from syntera.wm import Window, GRAY
from syntera.apps import toolbar

def run(os_):
    win = Window(os_, "Settings", 420, 520)
    def row(text, key, lo, hi, step=1):
        s = tk.Scale(win.body, label=text, from_=lo, to=hi, resolution=step, orient="horizontal", bg=GRAY)
        s.set(os_.config[key]); s.pack(fill="x", padx=8)
        s.config(command=lambda v: os_.set(key, float(v) if step < 1 else int(float(v))))
    tk.Label(win.body, text="Wallpaper", bg=GRAY).pack()
    bar = toolbar(win, *[(n, lambda n=n: os_.set("wallpaper", n)) for n in ("aero", "ocean", "classic", "clear")])
    row("Video pixelation (lower = bigger)", "PIXEL_WIDTH", 48, 640, 8)
    row("Color levels", "COLOR_LEVELS", 2, 16)
    row("Bitcrush: rate, Hz", "BITCRUSH_RATE", 4000, 44100, 25)
    row("Bitcrush: bit depth", "BITCRUSH_BITS", 4, 16)
    row("Video volume", "SOUND_VOLUME", 0, 1, 0.05)
    row("System sounds (0/1)", "ui_sounds", 0, 1)
    return win

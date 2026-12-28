"""paint: SynteraOS utility."""
import io
import os
import tkinter as tk
from tkinter import simpledialog, colorchooser
from PIL import Image, ImageDraw
from syntera.wm import Window, GRAY
from syntera.apps import toolbar

def run(os_):
    win = Window(os_, "Paint", 660, 500)
    img = Image.new("RGB", (640, 400), "white")
    draw = ImageDraw.Draw(img)
    pen = {"color": "#000000", "last": None}
    def color():
        pen["color"] = colorchooser.askcolor(parent=win)[1] or pen["color"]
    def save():
        name = simpledialog.askstring("Save", "Picture name:", parent=win)
        if name:
            path = os.path.join(os_.drive, "PICTURES", os.path.basename(name).split(".")[0] + ".png")
            buffer = io.BytesIO()
            img.save(buffer, "PNG")
            data = buffer.getvalue()
            exists = os.path.exists(path)
            extra = len(data) - (os.path.getsize(path) if exists else 0)
            if (extra > 0 or not exists) and not os_.has_room(extra):
                return
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
    bar = toolbar(win, ("Color", color), ("Save", save))
    size = tk.Scale(bar, from_=1, to=30, orient="horizontal", bg=GRAY)
    size.set(4); size.pack(side="left")
    cv = tk.Canvas(win.body, width=640, height=400, bg="white", highlightthickness=0, cursor="pencil")
    cv.pack(anchor="nw")
    def move(e):
        a, b = pen["last"] or (e.x, e.y), (e.x, e.y)
        cv.create_line(*a, *b, fill=pen["color"], width=size.get(), capstyle="round")
        draw.line([a, b], fill=pen["color"], width=size.get())
        pen["last"] = b
    cv.bind("<Button-1>", move); cv.bind("<B1-Motion>", move)
    cv.bind("<ButtonRelease-1>", lambda e: pen.update(last=None))
    return win

"""notepad: SynteraOS utility."""
import os
import tkinter as tk
from tkinter import simpledialog
from syntera.wm import Window
from syntera.apps import toolbar

def run(os_, path=None):
    win = Window(os_, "Notepad", 600, 420)
    state = {"path": path}
    def save():
        if not state["path"]:
            name = simpledialog.askstring("Save", "File name:", parent=win)
            if not name:
                return
            state["path"] = os.path.join(os_.drive, "DOCS", os.path.basename(name))
        data = text.get("1.0", "end-1c").encode("utf-8")
        exists = os.path.exists(state["path"])
        extra = len(data) - (os.path.getsize(state["path"]) if exists else 0)
        if (extra > 0 or not exists) and not os_.has_room(extra, state["path"]):
            return
        os.makedirs(os.path.dirname(state["path"]), exist_ok=True)
        with open(state["path"], "wb") as f:
            f.write(data)
        win.label.config(text="Notepad - " + os.path.basename(state["path"]))
    toolbar(win, ("Save", save), ("New", lambda: run(os_).show()))
    text = tk.Text(win.body, font=("Consolas", 11), undo=True, bd=2, relief="sunken")
    text.pack(fill="both", expand=True)
    if path:
        with open(path, encoding="utf-8", errors="replace") as f:
            text.insert("1.0", f.read())
    win.focus_widget = text
    return win

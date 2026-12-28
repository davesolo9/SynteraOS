"""calc: SynteraOS utility."""
import re
import tkinter as tk
from syntera.wm import Window, BTN

def run(os_):
    win = Window(os_, "Calculator", 260, 300)
    value = tk.StringVar()
    entry = tk.Entry(win.body, textvariable=value, font=("Consolas", 16), justify="right")
    entry.grid(row=0, column=0, columnspan=4, sticky="we")
    def press(k):
        if k == "C":
            value.set("")
        elif k == "=":
            expr = value.get()
            try:
                if not re.fullmatch(r"[\d+\-*/. ()]{1,40}", expr) or "**" in expr:
                    raise ValueError
                value.set(f"{eval(expr):.12g}")
            except Exception:
                value.set("Error")
        else:
            value.set(value.get() + k)
    for i, k in enumerate("789/456*123-0.=+C"):
        tk.Button(win.body, text=k, width=4, height=1, command=lambda k=k: press(k), **BTN).grid(row=1 + i // 4, column=i % 4, sticky="nsew")
    for i in range(4):
        win.body.columnconfigure(i, weight=1)
    entry.bind("<Return>", lambda e: press("="))
    win.focus_widget = entry
    return win

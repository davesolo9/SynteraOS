"""Оконный менеджер в стиле Windows 95."""
import tkinter as tk

GRAY, NAVY = "#C0C0C0", "#000080"
BTN = dict(bg=GRAY, activebackground=GRAY, relief="raised", bd=2)

class Window(tk.Frame):
    def __init__(self, wm, title, w, h, on_close=None):
        super().__init__(wm.root, bg=GRAY, bd=3, relief="raised")
        self.wm, self.on_close, self.big = wm, on_close, False
        n = len(wm.windows) % 6
        self.geo = dict(x=130 + n * 30, y=30 + n * 30, width=w, height=h)
        self.bar = tk.Frame(self, bg=NAVY)
        self.bar.pack(fill="x")
        self.label = tk.Label(self.bar, text=title, bg=NAVY, fg="white", font=("Tahoma", 10, "bold"))
        self.label.pack(side="left", padx=4)
        for text, cmd in (("✕", self.close), ("□", self.maximize), ("_", self.minimize)):
            tk.Button(self.bar, text=text, command=cmd, width=2, pady=0, **BTN).pack(side="right", padx=1, pady=1)
        self.body = tk.Frame(self, bg=GRAY)
        self.body.pack(fill="both", expand=True)
        grip = tk.Label(self, text="◢", bg=GRAY, cursor=wm.cursors["size"])
        grip.place(relx=1, rely=1, anchor="se")
        grip.bind("<B1-Motion>", self.resize)
        self.grip = grip
        for widget in (self.bar, self.label):
            widget.bind("<Button-1>", self.grab)
            widget.bind("<B1-Motion>", self.drag)
            widget.bind("<Double-Button-1>", lambda e: self.maximize())
        self.task = tk.Button(wm.tasks, text=title[:18], width=18, command=self.show, **BTN)
        self.focus_widget = self.body
        wm.windows.append(self)

    def grab(self, e):
        self.show()
        self.start = e.x_root - self.geo["x"], e.y_root - self.geo["y"]

    def drag(self, e):
        if not self.big:
            self.geo.update(x=e.x_root - self.start[0], y=max(0, e.y_root - self.start[1]))
            self.place(**self.geo)

    def resize(self, e):
        self.geo.update(width=max(260, e.x_root - self.winfo_rootx()),
                        height=max(160, e.y_root - self.winfo_rooty()))
        self.place(**self.geo)

    def show(self):
        if self.big:
            self.place(x=0, y=0, width=self.wm.root.winfo_width(), height=self.wm.root.winfo_height() - 36)
        else:
            self.place(**self.geo)
        self.task.pack(side="left", padx=1)
        self.lift(); self.grip.lift()
        for other in self.wm.windows:
            color = NAVY if other is self else "#808080"
            other.bar.config(bg=color); other.label.config(bg=color)
            other.task.config(relief="sunken" if other is self else "raised")
        self.wm.bar.lift()
        self.focus_widget.focus_set()

    def maximize(self):
        self.big = not self.big
        self.show()

    def minimize(self):
        self.place_forget()
        self.task.config(relief="raised")

    def close(self):
        if self.on_close:          # окно DOS только прячется: сеанс сохраняется
            self.on_close()
            self.place_forget(); self.task.pack_forget()
        else:
            self.wm.windows.remove(self)
            self.task.destroy(); self.destroy()

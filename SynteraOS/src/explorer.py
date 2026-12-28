"""explorer: SynteraOS utility."""
import os
import tkinter as tk
from PIL import Image, ImageTk
from syntera.wm import Window, BTN, GRAY

HOME = "syntera.net"

def normal(url):
    url = url.strip().lower()
    for start in ("http://", "https://", "www."):
        if url.startswith(start):
            url = url[len(start):]
    return url.rstrip("/") or HOME

def load(os_, url):
    """Единственное место, где берутся страницы. Настоящий интернет добавлять сюда."""
    folder = os.path.join(os_.drive, "CORE", "NET", *url.split("/"))
    if ".." not in url and os.path.isfile(os.path.join(folder, "index.page")):
        with open(os.path.join(folder, "index.page"), encoding="utf-8") as f:
            return folder, f.read()
    return folder, ("title Cannot find server\nh The page cannot be displayed\nhr\n"
                    f"p Syntera Explorer could not open http://{url}/\n"
                    "p This computer is not connected to the Internet.\n"
                    f"link Return to the Syntera Home Page|{HOME}")

def run(os_, address=HOME):
    win = Window(os_, "Syntera Explorer", 660, 520)
    history, place = [], [-1]
    pictures, blinking, anchors = [], [], {}

    bar = tk.Frame(win.body, bg=GRAY)
    bar.pack(fill="x")
    row = tk.Frame(win.body, bg=GRAY)
    row.pack(fill="x")
    tk.Label(row, text="Address:", bg=GRAY).pack(side="left", padx=4)
    entry = tk.Entry(row, bd=2, relief="sunken")
    entry.pack(side="left", fill="x", expand=True, padx=4, pady=2)
    status = tk.Label(win.body, anchor="w", bg=GRAY, bd=2, relief="sunken")
    status.pack(side="bottom", fill="x")
    frame = tk.Frame(win.body, bd=2, relief="sunken")
    frame.pack(fill="both", expand=True)
    scroll = tk.Scrollbar(frame)
    scroll.pack(side="right", fill="y")
    page = tk.Text(frame, bg=GRAY, fg="black", wrap="word", bd=0, padx=16, pady=8,
                   font=("Times New Roman", 12), cursor=os_.cursors["arrow"],
                   yscrollcommand=scroll.set)
    page.pack(fill="both", expand=True)
    scroll.config(command=page.yview)
    page.tag_configure("all", justify="center", spacing1=3, spacing3=3)
    page.tag_configure("h", font=("Times New Roman", 17, "bold"), foreground="#000080")
    page.tag_configure("blink", font=("Times New Roman", 12, "bold"), foreground="#C00000")

    def follow(target):
        if target == "#top":
            page.yview_moveto(0)
        elif target.startswith("#"):
            page.yview(anchors.get(target[1:], "1.0"))
        else:
            visit(target)

    def render(url):
        folder, source = load(os_, url)
        page.config(state="normal")
        page.delete("1.0", "end")
        pictures.clear(); blinking.clear(); anchors.clear()
        for number, line in enumerate(source.splitlines()):
            kind, _, rest = line.partition(" ")
            if kind == "title":
                win.label.config(text=rest + " - Syntera Explorer")
            elif kind == "anchor":
                anchors[rest] = page.index("end-1c")
            elif kind in ("h", "p"):
                page.insert("end", rest + "\n", ("all", kind))
            elif kind == "blink":
                start = page.index("end-1c")
                page.insert("end", rest + "\n", ("all", "blink"))
                blinking.append((start, page.index("end-1c")))
            elif kind == "link":
                text, _, target = rest.partition("|")
                tag = f"link{number}"
                page.tag_configure(tag, foreground="#0000EE", underline=True)
                page.tag_bind(tag, "<Button-1>", lambda e, t=target: follow(t))
                page.tag_bind(tag, "<Enter>", lambda e, t=target: (page.config(cursor=os_.cursors["hand"]), status.config(text=t)))
                page.tag_bind(tag, "<Leave>", lambda e: (page.config(cursor=os_.cursors["arrow"]), status.config(text="Document: Done")))
                page.insert("end", text, ("all", tag))
                page.insert("end", "\n", "all")
            elif kind == "img" and os.path.isfile(os.path.join(folder, rest)):
                pictures.append(ImageTk.PhotoImage(Image.open(os.path.join(folder, rest))))
                page.image_create("end", image=pictures[-1])
                page.tag_add("all", "end-2c")
                page.insert("end", "\n", "all")
            elif kind == "hr":
                line_ = tk.Frame(page, width=560, height=4, bd=2, relief="sunken", bg=GRAY)
                page.window_create("end", window=line_)
                page.tag_add("all", "end-2c")
                page.insert("end", "\n", "all")
            elif kind == "counter":
                visits = os_.config.get("visits", 0)
                page.insert("end", f"You are visitor number {visits:06d}\n", ("all", "h"))
        page.config(state="disabled")
        entry.delete(0, "end")
        entry.insert(0, f"http://{url}/")
        status.config(text="Document: Done")

    def visit(url):
        url = normal(url)
        if url == HOME:
            os_.set("visits", os_.config.get("visits", 0) + 1)
        history[place[0] + 1:] = []
        history.append(url)
        place[0] = len(history) - 1
        render(url)

    def step(direction):
        if 0 <= place[0] + direction < len(history):
            place[0] += direction
            render(history[place[0]])

    for text, command in (("Back", lambda: step(-1)), ("Forward", lambda: step(1)),
                          ("Home", lambda: visit(HOME)), ("Refresh", lambda: render(history[place[0]]))):
        tk.Button(bar, text=text, width=8, command=command, **BTN).pack(side="left", padx=1, pady=2)
    tk.Button(row, text="Go", command=lambda: visit(entry.get()), **BTN).pack(side="right", padx=4)
    entry.bind("<Return>", lambda e: visit(entry.get()))

    def blink(on):
        if not win.winfo_exists():
            return
        page.tag_configure("blink", foreground="#C00000" if on else GRAY)
        os_.root.after(500, lambda: blink(not on))

    visit(address)
    blink(True)
    return win

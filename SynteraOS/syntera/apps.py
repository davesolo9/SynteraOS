"""Проводник и просмотр файлов. Утилиты лежат в My Computer/C_DRIVE/Utilites."""
import os, time, wave, threading
import tkinter as tk
import numpy as np
from tkinter import ttk
from PIL import Image, ImageTk
from .wm import Window, BTN, GRAY, NAVY
from . import dos_core as dos, shell, disk, drives

def toolbar(win, *buttons):
    bar = tk.Frame(win.body, bg=GRAY)
    bar.pack(fill="x")
    for text, cmd in buttons:
        tk.Button(bar, text=text, command=cmd, **BTN).pack(side="left", padx=1)
    return bar


def picture(os_, path):
    win = Window(os_, os.path.basename(path), 660, 500)
    img = Image.open(path).convert("RGB")
    frame = np.array(img)[:, :, ::-1]           # RGB -> BGR, как кадр видео
    photo = ImageTk.PhotoImage(dos.retro_frame(frame, (640, 440)))
    label = tk.Label(win.body, image=photo, bg="black")
    label.image = photo
    label.pack(fill="both", expand=True)
    return win

def player(os_, path):
    """Проигрыватель: звук с тем же биткрашем, что и у видео."""
    os_.close_player()                      # одновременно играет только один файл
    if os_.dos_window and os_.dos.playing:
        os_.dos.interrupted.set()
    win = Window(os_, "Player", 380, 170)
    state = {"wav": None, "start": None, "total": 0, "closed": False, "result": None}

    screen = tk.Frame(win.body, bg="black", bd=2, relief="sunken")
    screen.pack(fill="x", padx=8, pady=6)
    tk.Label(screen, text=os.path.basename(path), bg="black", fg="#00FF00", font=("Consolas", 10), anchor="w").pack(fill="x", padx=4)
    status = tk.Label(screen, text="Loading...", bg="black", fg="#00FF00", font=("Consolas", 14), anchor="w")
    status.pack(fill="x", padx=4)
    track = tk.Canvas(win.body, height=12, bg="white", bd=2, relief="sunken", highlightthickness=0)
    track.pack(fill="x", padx=8)

    def clock(seconds):
        return f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"
    def show(passed):
        status.config(text=f"{clock(passed)} / {clock(state['total'])}")
        width = track.winfo_width() * passed / state["total"] if state["total"] else 0
        track.delete("all")
        track.create_rectangle(0, 0, width, 20, fill=NAVY, width=0)
    def play():
        if state["wav"]:
            dos.start_sound(state["wav"])
            state["start"] = time.perf_counter()
    def stop():
        if state["start"] is not None:
            dos.halt_sound()
            state["start"] = None
            show(0)

    buttons = tk.Frame(win.body, bg=GRAY)
    buttons.pack(pady=6)
    for text, cmd in (("► Play", play), ("■ Stop", stop)):
        tk.Button(buttons, text=text, command=cmd, width=10, **BTN).pack(side="left", padx=4)

    def load():                             # в отдельном потоке, чтобы окно не зависало
        state["result"] = dos.prepare_sound(path)
    def tick():
        if state["closed"]:
            if state["result"] is None:     # ждём загрузку, чтобы удалить временный файл
                os_.root.after(100, tick)
            else:
                dos.stop_sound(state["result"][0])
            return
        if state["result"] and not state["wav"]:
            wav_path, error = state["result"]
            if not wav_path:
                status.config(text=error or "Could not open the file", font=("Consolas", 9))
                return
            with wave.open(wav_path, "rb") as f:
                state["total"] = f.getnframes() / f.getframerate()
            state["wav"] = wav_path
            play()
        if state["start"] is not None:
            passed = time.perf_counter() - state["start"]
            if passed >= state["total"]:
                state["start"] = None
                show(state["total"])
            else:
                show(passed)
        os_.root.after(100, tick)

    def closed(e):
        state["closed"] = True
        if state["wav"]:
            dos.stop_sound(state["wav"])
            state["result"] = (None, None)
        os_.player = None
    win.bind("<Destroy>", closed)
    win.busy = lambda: state["start"] is not None
    os_.player = win
    threading.Thread(target=load, daemon=True).start()
    tick()
    return win

def files(os_, start=None):
    """Проводник: объекты можно перетаскивать между окнами и на рабочий стол."""
    win = Window(os_, "My Computer", 520, 420)
    here = [start or os_.computer]          # сначала «Мой компьютер», в нём диск C:
    state = {"seen": None, "images": []}
    def at_computer():
        return here[0] == os_.computer
    def path_of(row):
        if not row:
            return None
        return os.path.join(here[0], box.item(row, "text")[1:])
    def selected():
        sel = box.selection()
        return path_of(sel[0]) if sel else None
    def refresh(force=True):
        if at_computer():
            rows = [(os_.drive, "Local Disk (C:)", disk.size(os_.drive), disk.CAPACITY, None)]
            rows += [(r, title, *drives.usage(r)) for r, title, _ in os_.usb]
            if force or (here[0], rows) != state["seen"]:
                state["seen"] = here[0], rows
                show_drives(rows)
                path_label.config(text="My Computer")
            return
        panel.pack_forget()
        box.pack(fill="both", expand=True)
        usb = os_.usb_root(here[0])
        if not usb and not drives.inside(here[0], os_.drive):     # флешку вынули
            here[0] = os_.computer
            return refresh()
        box.configure(style="Files.Treeview")
        while here[0] != os_.drive and not os.path.isdir(here[0]):    # папку унесли или удалили
            here[0] = os.path.dirname(here[0])
        names = sorted((n for n in os.listdir(here[0]) if n != ".keep"),
                       key=lambda n: (not os.path.isdir(os.path.join(here[0], n)), n.lower()))
        seen = here[0], [(n, shell.ant_of(os.path.join(here[0], n))) for n in names]
        if not force and seen == state["seen"]:
            return
        state["seen"] = seen
        chosen = selected() if box.selection() else None
        box.delete(*box.get_children())
        state["images"] = []
        for n in names:
            image = shell.icon(os_, os.path.join(here[0], n), 16)
            state["images"].append(image)
            row = box.insert("", "end", text=" " + n, image=image)
            if os.path.join(here[0], n) == chosen:
                box.selection_set(row)
        root, letter = (usb, usb) if usb else (os_.drive, "C:\\")
        rel = os.path.relpath(here[0], root)
        path_label.config(text=letter.rstrip("\\") + "\\" + ("" if rel == "." else rel))
    def show_drives(rows):
        """Все диски одинаково: значок, название, маленькая шкала."""
        box.pack_forget()
        for tile in panel.winfo_children():
            tile.destroy()
        panel.pack(fill="both", expand=True)
        state["drive"] = None
        for root, title, used, total, free in rows:
            free = max(0, total - used) if free is None else free
            share = used / total if total else 0
            tile = tk.Frame(panel, bg="white", padx=8, pady=6)
            tile.pack(fill="x")
            image = shell.icon(os_, root, 32)
            picture = tk.Label(tile, image=image, bg="white")
            picture.image = image
            picture.grid(row=0, column=0, rowspan=3, padx=(0, 10))
            name = tk.Label(tile, text=title, bg="white", font=("Tahoma", 10))
            name.grid(row=0, column=1, sticky="w")
            bar = tk.Canvas(tile, width=150, height=9, bg="white", highlightthickness=1,
                            highlightbackground="#808080")
            filled = int(150 * share)          # только целые пиксели: никогда не больше занятого
            if filled:                         # 1 px слева занимает рамка
                bar.create_rectangle(1, 1, 1 + filled, 10, width=0,
                                     fill="#C00000" if share >= 0.9 else "#000080")
            bar.grid(row=1, column=1, sticky="w")
            info = tk.Label(tile, bg="white", fg="#404040", font=("Tahoma", 8),
                            text=f"{disk.readable(used)} used, {disk.readable(free)} free of "
                                 f"{disk.readable(total)} ({share:.1%} full)")
            info.grid(row=2, column=1, sticky="w")
            for widget in (tile, picture, name, bar, info):
                widget.bind("<Button-1>", lambda e, r=root, n=name: pick(r, n))
                widget.bind("<Double-Button-1>", lambda e, r=root: browse(r))
                widget.bind("<Button-3>", lambda e, r=root: drive_menu(e, r))
            tile.accept_drop = lambda source, x, y, r=root: shell.move(os_, source, r)
    def pick(root, label):
        for tile in panel.winfo_children():
            tile.grid_slaves(row=0, column=1)[0].config(bg="white", fg="black")
        label.config(bg="#000080", fg="white")
        state["drive"] = root
    def drive_menu(e, root):
        popup = tk.Menu(os_.root, tearoff=0)
        popup.add_command(label="Open", command=lambda: browse(root))
        popup.tk_popup(e.x_root, e.y_root)
    def browse(path):
        here[0] = path
        refresh()
    def open_(e=None):
        p = state.get("drive") if at_computer() else selected()
        if not p:
            return
        if os.path.isdir(p) and not shell.ant_of(p):
            browse(p)
        else:
            os_.open_file(p)
    def up():
        if at_computer():
            return
        top = here[0] in (os_.drive, os_.usb_root(here[0]))
        browse(os_.computer if top else os.path.dirname(here[0]))
    def create():
        if not at_computer():
            shell.new_folder(os_, here[0], win)
    def delete():
        p = None if at_computer() else selected()
        if p:
            shell.delete(os_, p, win)               # диск C: защищён
    def menu(e):
        row = box.identify_row(e.y)
        if row:
            box.selection_set(row)
        shell.context_menu(os_, e, path_of(row), here[0], browse, win)
    def drop(source, x_root, y_root):
        folder = here[0]
        row = box.identify_row(y_root - box.winfo_rooty()) if box.winfo_containing(x_root, y_root) is box else ""
        under = path_of(row)
        if under and under != source and os.path.isdir(under) and not shell.ant_of(under):
            folder = under
        if folder == os_.computer:                  # рядом с диском ничего класть нельзя
            return
        shell.move(os_, source, folder)
    toolbar(win, ("Up", up), ("Open", open_), ("New Folder", create),
            ("Delete", delete), ("Refresh", refresh))
    path_label = tk.Label(win.body, anchor="w", bg="white", relief="sunken", bd=2)
    path_label.pack(fill="x")
    ttk.Style().configure("Files.Treeview", font=("Tahoma", 10), rowheight=22)
    box = ttk.Treeview(win.body, show="tree", selectmode="browse", style="Files.Treeview")
    box.pack(fill="both", expand=True)
    panel = tk.Frame(win.body, bg="white", bd=2, relief="sunken")
    box.bind("<Double-Button-1>", open_)
    box.bind("<Button-3>", menu)
    os_.drag.source(box, lambda e: path_of(box.identify_row(e.y)))
    win.accept_drop = drop
    os_.views[win] = refresh
    win.bind("<Destroy>", lambda e: os_.views.pop(win, None) if e.widget is win else None)
    refresh()
    return win

def usb_window(os_, drive):
    """Информационное окно о только что вставленной флешке."""
    root, title, system = drive
    used, total, free = drives.usage(root)
    win = Window(os_, "USB Drive Detected", 360, 250)
    image = shell.icon(os_, root, 32)
    picture = tk.Label(win.body, image=image, text="  " + title, compound="left", font=("Tahoma", 11, "bold"), bg=GRAY)
    picture.image = image
    picture.pack(anchor="w", padx=12, pady=8)
    lines = [f"File system: {system or 'unknown'}", f"Capacity: {disk.readable(total)}",
             f"Used: {disk.readable(used)} ({used / total if total else 0:.1%})", f"Free: {disk.readable(free)}"]
    tk.Label(win.body, text="\n".join(lines), justify="left", font=("Tahoma", 10), bg=GRAY).pack(anchor="w", padx=14)
    buttons = tk.Frame(win.body, bg=GRAY)
    buttons.pack(pady=10)
    tk.Button(buttons, text="Open", width=9, command=lambda: (win.close(), os_.launch(files, root))).pack(side="left", padx=6)
    tk.Button(buttons, text="OK", width=9, command=win.close).pack(side="left", padx=6)
    return win

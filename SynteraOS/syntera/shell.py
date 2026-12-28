"""Утилиты из папок, перетаскивание и рабочий стол.

Утилита это папка, в которой есть файл .ANT и папка Icons со значком.
.ANT это программа Windows (переименованный .EXE) или программа ANT1 (см. antvm.py).
"""
import os, shutil, subprocess
import tkinter as tk
from tkinter import messagebox, simpledialog
from PIL import Image, ImageTk
from . import antvm, disk, drives

PICTURES = (".png", ".ico", ".bmp", ".gif", ".jpg", ".jpeg")

# --- утилиты ---

def entry(folder, name, is_dir):
    """Путь к файлу или папке name (без учёта регистра) внутри folder."""
    try:
        for n in sorted(os.listdir(folder), key=str.lower):
            path = os.path.join(folder, n)
            if n.lower() == name.lower() and os.path.isdir(path) == is_dir:
                return path
    except OSError:
        pass

def ant_of(folder):
    """Путь к .ANT, если папка является утилитой, иначе None."""
    if not os.path.isdir(folder) or not entry(folder, "Icons", True):
        return None
    ants = sorted((n for n in os.listdir(folder) if n.lower().endswith(".ant")
                   and os.path.isfile(os.path.join(folder, n))), key=str.lower)
    own = os.path.basename(folder).lower() + ".ant"
    ants.sort(key=lambda n: n.lower() != own)
    return os.path.join(folder, ants[0]) if ants else None

def icon_path(folder):
    icons = entry(folder, "Icons", True)
    if not icons:
        return None
    names = sorted((n for n in os.listdir(icons) if n.lower().endswith(PICTURES)), key=str.lower)
    names.sort(key=lambda n: os.path.splitext(n)[0].lower() != "icon")
    return os.path.join(icons, names[0]) if names else None

def icon(os_, path, size):
    """Значок файла, папки или утилиты размером size x size."""
    img = None
    if path == os_.drive or os_.usb_root(path) == path:
        img = os_.image("icons", "drive.png")
    elif ant_of(path):
        try:
            img = Image.open(icon_path(path)).convert("RGBA")
        except Exception:                       # значка нет или он испорчен
            img = os_.image("icons", "app.png")
    if img is None:
        img = os_.image("icons", ("folder" if os.path.isdir(path) else "document") + ".png")
        if size > 32:
            size_in = size * 3 // 4             # папки и файлы чуть меньше утилит
            back = Image.new("RGBA", (size, size))
            back.paste(img.resize((size_in, size_in), Image.NEAREST), ((size - size_in) // 2,) * 2)
            img = back
    method = Image.NEAREST if img.width <= size else Image.LANCZOS
    return ImageTk.PhotoImage(img.resize((size, size), method))

def program_type(path):
    """None: не программа Windows; иначе "console" или "window"."""
    with open(path, "rb") as f:
        if f.read(2) != b"MZ":
            return None
        f.seek(0x3C)
        f.seek(int.from_bytes(f.read(4), "little") + 92)     # поле Subsystem в заголовке PE
        return "console" if int.from_bytes(f.read(2), "little") == 3 else "window"

def run_ant(os_, path, *args):
    """Запускает .ANT. Возвращает окно, если утилита его создала."""
    kind = program_type(path)
    if kind:
        if os.name != "nt":
            raise OSError("This program can only run on Windows.")
        if kind == "console":                    # текстовая программа работает в окне MS-DOS
            os_.run_in_dos("RUN", path)
        else:
            subprocess.Popen([path, *args], cwd=os.path.dirname(path))
        return None
    with open(path, "rb") as f:
        space = antvm.load(f.read(), path)
    if "run" not in space:
        raise ValueError("The .ANT program has no run(os_) function.")
    return space["run"](os_, *args)

def installed(os_):
    """Утилиты из C:\\Utilites и с рабочего стола: [(название, папка)]."""
    found, seen = [], set()
    for base in (os_.utilities, os_.desktop_dir):
        if os.path.isdir(base):
            for n in os.listdir(base):
                ant = ant_of(os.path.join(base, n))
                if ant:
                    with open(ant, "rb") as f:        # одинаковые копии показываем один раз
                        key = n.lower(), f.read()
                    if key not in seen:
                        seen.add(key)
                        found.append((n, os.path.join(base, n)))
    return sorted(found, key=lambda item: item[0].lower())

# --- действия с файлами ---

def is_system(os_, path):
    if os_.usb_root(path) == path:
        return True
    return os.path.normcase(path) in map(os.path.normcase, (os_.computer, os_.drive, os_.utilities, os_.desktop_dir))

def move(os_, source, folder):
    """Переносит файл или папку в folder. True, если перенесено."""
    name = os.path.basename(source)
    target = os.path.join(folder, name)
    src, dst = (os.path.normcase(os.path.abspath(p)) for p in (source, folder))
    if os.path.dirname(src) == dst or src == dst:
        return False
    try:
        if is_system(os_, source):
            raise OSError("This is a system folder and cannot be moved.")
        if dst.startswith(src + os.sep):
            raise OSError("Cannot move a folder into itself.")
        if os.path.exists(target):
            raise OSError(f"“{name}” already exists here.")
        if os_.usb_root(source) != os_.usb_root(folder):     # между дисками только копия
            return copy(os_, source, target)
        shutil.move(source, target)
    except (OSError, shutil.Error) as e:
        os_.sound("error")
        messagebox.showerror("Move", str(e))
        return False
    os_.moved(source, target)
    return True

def copy(os_, source, target):
    if not os_.has_room(disk.size(source), os.path.dirname(target)):
        return False
    try:
        if os.path.isdir(source):
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
    except (OSError, shutil.Error):
        if os.path.isdir(target):                    # не оставлять половину копии
            shutil.rmtree(target, ignore_errors=True)
        elif os.path.exists(target):
            os.remove(target)
        raise
    os_.refresh()
    return True

def delete(os_, path, parent=None):
    if is_system(os_, path):
        return messagebox.showerror("Delete", "This is a system folder.")
    if messagebox.askyesno("Delete", f"Delete {os.path.basename(path)}?" + ("\nThis permanently removes it from the real USB drive." if os_.usb_root(path) else ""), parent=parent):
        try:
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
        except OSError as e:
            messagebox.showerror("Delete", str(e))
        os_.refresh()

def new_folder(os_, folder, parent=None):
    if not os_.has_room(0, folder):
        return
    name = simpledialog.askstring("New Folder", "Name:", parent=parent)
    if name:
        try:
            os.makedirs(os.path.join(folder, os.path.basename(name)), exist_ok=True)
        except OSError as e:
            messagebox.showerror("New Folder", str(e))
        os_.refresh()

def context_menu(os_, event, path, folder, browse, parent=None):
    """Меню правой кнопки. path: значок под мышью или None, folder: текущая папка."""
    menu = tk.Menu(os_.root, tearoff=0)
    if path:
        menu.add_command(label="Open", command=lambda: browse(path) if os.path.isdir(path) and not ant_of(path) else os_.open_file(path))
        if ant_of(path):
            menu.add_command(label="Open as Folder", command=lambda: browse(path))
        menu.add_command(label="Delete", command=lambda: delete(os_, path, parent))
    else:
        menu.add_command(label="New Folder", command=lambda: new_folder(os_, folder, parent))
        menu.add_command(label="Refresh", command=os_.refresh)
    menu.tk_popup(event.x_root, event.y_root)

# --- перетаскивание ---

class Drag:
    """Перетаскивание внутри SynteraOS. Приёмник это виджет с методом accept_drop."""
    def __init__(self, os_):
        self.os, self.item, self.ghost = os_, None, None

    def source(self, widget, pick):
        """pick(event) возвращает путь под мышью или None."""
        def press(e):
            path = pick(e)
            self.item = (path, e.x_root, e.y_root) if path else None
        widget.bind("<Button-1>", press, add="+")
        widget.bind("<B1-Motion>", self.motion, add="+")
        widget.bind("<ButtonRelease-1>", self.release, add="+")

    def motion(self, e):
        if not self.item:
            return
        path, x, y = self.item
        if not self.ghost:
            if abs(e.x_root - x) + abs(e.y_root - y) < 8:
                return
            photo = icon(self.os, path, 32)
            self.ghost = tk.Label(self.os.root, image=photo, text=os.path.basename(path), compound="left",
                                  bg="#C0C0C0", bd=1, relief="solid")
            self.ghost.image = photo
        root = self.os.root
        self.ghost.place(x=e.x_root - root.winfo_rootx() + 14, y=e.y_root - root.winfo_rooty() + 10)
        self.ghost.lift()

    def release(self, e):
        item, ghost, self.item, self.ghost = self.item, self.ghost, None, None
        if not ghost:
            return
        ghost.destroy()
        widget = self.os.root.winfo_containing(e.x_root, e.y_root)
        while widget is not None and not hasattr(widget, "accept_drop"):
            widget = widget.master
        if widget is not None and os.path.exists(item[0]):
            widget.accept_drop(item[0], e.x_root, e.y_root)

# --- рабочий стол ---

CELL_W, CELL_H = 108, 100

class Desktop:
    def __init__(self, os_, canvas):
        self.os, self.canvas = os_, canvas
        self.items, self.photos, self.cells = {}, [], {}   # номер элемента -> путь
        canvas.accept_drop = self.accept_drop
        os_.drag.source(canvas, lambda e: self.at(e.x, e.y))
        canvas.bind("<Double-Button-1>", self.open)
        canvas.bind("<Button-3>", lambda e: context_menu(os_, e, self.at(e.x, e.y), os_.desktop_dir, self.browse))

    def paths(self):
        """Только то, что лежит в C:\\Desktop: сначала утилиты, потом остальное."""
        folder = self.os.desktop_dir
        if not os.path.isdir(folder):
            return []
        return sorted((os.path.join(folder, n) for n in os.listdir(folder) if n != ".keep"),
                      key=lambda p: (not ant_of(p), os.path.basename(p).lower()))

    def key(self, path):
        return os.path.relpath(path, self.os.drive).replace(os.sep, "/")

    def grid(self):
        """Сколько столбцов и строк помещается на столе."""
        return (max(1, self.canvas.winfo_width() // CELL_W),
                max(1, self.canvas.winfo_height() // CELL_H))

    def free_cell(self, wanted, taken):
        """Свободная ячейка, ближайшая к wanted."""
        cols, rows = self.grid()
        free = [(c, r) for c in range(cols) for r in range(rows) if (c, r) not in taken]
        return min(free, key=lambda c: (c[0] - wanted[0]) ** 2 + (c[1] - wanted[1]) ** 2, default=(0, 0))

    def label(self, path):
        name = os.path.basename(path)               # длинное имя не должно лезть в соседнюю ячейку
        return name if len(name) <= 24 else name[:23] + "…"

    def draw(self):
        self.canvas.delete("item")
        self.items, self.photos, self.cells = {}, [], {}
        paths, saved = self.paths(), self.os.config["positions"]
        cols, rows = self.grid()
        cells, taken, changed = {}, set(), False
        # сначала значки с запомненным местом, потом новые
        for path in sorted(paths, key=lambda p: self.key(p) not in saved):
            key = self.key(path)
            if key in saved:
                wanted = (round(saved[key][0] / CELL_W), round(saved[key][1] / CELL_H))
                cell = self.free_cell(wanted, taken)
                keep = wanted[0] < cols and wanted[1] < rows    # не забывать место, если экран стал меньше
            else:
                cell = next(((c, r) for c in range(cols) for r in range(rows) if (c, r) not in taken), (0, 0))
                keep = True
            place = [cell[0] * CELL_W, cell[1] * CELL_H]
            if keep and saved.get(key) != place and self.canvas.winfo_height() > 200:
                saved[key], changed = place, True
            cells[path] = cell
            taken.add(cell)
        if changed:
            self.os.save()
        for number, path in enumerate(paths):
            x, y = cells[path][0] * CELL_W, cells[path][1] * CELL_H
            self.cells[path] = cells[path]
            tags = ("item", f"n{number}")
            photo = icon(self.os, path, 64)
            self.photos.append(photo)
            self.canvas.create_image(x + CELL_W // 2, y + 36, image=photo, tags=tags)
            self.canvas.create_text(x + CELL_W // 2, y + 70, text=self.label(path), fill="white",
                                    font=("Tahoma", 9), width=CELL_W - 6, anchor="n", justify="center", tags=tags)
            self.items[f"n{number}"] = path

    def at(self, x, y):
        for item in reversed(self.canvas.find_overlapping(x, y, x, y)):
            for tag in self.canvas.gettags(item):
                if tag in self.items:
                    return self.items[tag]

    def browse(self, path):
        self.os.launch(self.os.explorer, path)

    def open(self, e):
        path = self.at(e.x, e.y)
        if path:
            if os.path.isdir(path) and not ant_of(path):
                self.browse(path)
            else:
                self.os.open_file(path)

    def accept_drop(self, source, x_root, y_root):
        x, y = x_root - self.canvas.winfo_rootx(), y_root - self.canvas.winfo_rooty()
        under = self.at(x, y)
        if under and under != source and os.path.isdir(under) and not ant_of(under):
            return move(self.os, source, under)
        if source not in self.items.values():                # пришло из проводника
            if not move(self.os, source, self.os.desktop_dir):
                return
            source = os.path.join(self.os.desktop_dir, os.path.basename(source))
        taken = {cell for path, cell in self.cells.items() if path != source}
        column, row = self.free_cell((x // CELL_W, y // CELL_H), taken)
        place = [column * CELL_W, row * CELL_H]
        self.os.config["positions"][self.key(source)] = place
        self.os.save()
        self.draw()

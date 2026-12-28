"""SynteraOS: загрузка, рабочий стол и панель задач."""
import os, sys, json, time, ctypes, threading
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
from syntera import dos_core as dos, apps, shell, disk, bsod, drives
from syntera.wm import Window, BTN, GRAY

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
CONFIG = os.path.join(ROOT, "settings.json")
DOS_KEYS = ("PIXEL_WIDTH", "COLOR_LEVELS", "BITCRUSH_RATE", "BITCRUSH_BITS", "SOUND_VOLUME")

class SynteraOS:
    def __init__(self):
        if os.name == "nt":
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        self.root = tk.Tk()
        self.root.title("SynteraOS")
        self.root.geometry("1200x750")
        self.set_cursors()                       # до создания остальных виджетов
        self.usb = []                            # вставленные флешки
        self.computer = os.path.join(ROOT, "My Computer")     # внутри только диск C:
        self.drive = os.path.join(self.computer, "C_DRIVE")
        self.utilities = os.path.join(self.drive, "Utilites")
        self.desktop_dir = os.path.join(self.drive, "Desktop")
        for folder in (self.utilities, self.desktop_dir):
            os.makedirs(folder, exist_ok=True)
        dos.base_dir = self.drive
        dos.current_path[:] = [self.drive]
        self.config = {k: getattr(dos, k) for k in DOS_KEYS} | {"wallpaper": "aero", "ui_sounds": 1, "positions": {}}
        try:
            with open(CONFIG, encoding="utf-8") as f:
                self.config |= json.load(f)
        except (OSError, ValueError):
            pass
        for k in DOS_KEYS:
            setattr(dos, k, self.config[k])
        self.windows, self.dos_window, self.fullscreen = [], None, False
        self.player = None
        self.explorer, self.views, self.drag = apps.files, {}, shell.Drag(self)
        self.shell = None
        used = disk.size(self.drive)
        if used > disk.CAPACITY:                 # диск переполнили в обход системы
            bsod.show(self.root, self.drive, used, self.boot)
        else:
            self.boot()

    def terminal(self, parent):
        t = dos.Terminal(parent)
        t.toggle_fullscreen = self.toggle_fullscreen
        t.on_audio = lambda path: self.launch(apps.player, path)
        t.on_video = self.close_player
        t.on_disk_full = self.disk_full
        t.on_ant = lambda path: self.launch(shell.run_ant, path)
        return t

    def close_player(self):
        if self.player:
            self.player.close()

    def start_program(self, term, program):
        dos.terminal = term
        sys.stdout = sys.stderr = sys.stdin = term
        def worker():
            program()
            term.output.put(("exit", None))
        threading.Thread(target=worker, daemon=True).start()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def boot(self):
        screen = tk.Frame(self.root)
        screen.place(x=0, y=0, relwidth=1, relheight=1)
        term = self.terminal(screen)
        def done():
            screen.place_forget()
            self.desktop()
        term.on_exit = done
        term.text.focus_set()
        def sequence():
            dos.intro()
            dos.bios_animation()
            dos.boot_animation()
        self.start_program(term, sequence)
        self.root.after(100, self.toggle_fullscreen)

    def image(self, *path):
        return Image.open(os.path.join(ASSETS, *path))

    def desktop(self):
        self.canvas = tk.Canvas(self.root, highlightthickness=0, bg="#008080")
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.bar = tk.Frame(self.root, bg=GRAY, bd=2, relief="raised")
        self.bar.place(x=0, rely=1, anchor="sw", relwidth=1, height=36)
        self.shell = shell.Desktop(self, self.canvas)
        menu = tk.Menu(self.root, tearoff=0, bg=GRAY, activebackground="#000080",
                       activeforeground="white", font=("Tahoma", 10))
        def fill_menu():                          # список берётся из папок при каждом открытии
            menu.delete(0, "end")
            self.menu_icons = []
            for title, folder in shell.installed(self):
                small = shell.icon(self, folder, 32)
                self.menu_icons.append(small)
                menu.add_command(label="  " + title, image=small, compound="left",
                                 command=lambda f=folder: self.open_file(f))
            menu.add_separator()
            menu.add_command(label="My Computer", command=lambda: self.launch(apps.files))
            menu.add_command(label="Full Screen (F11)", command=self.toggle_fullscreen)
            menu.add_command(label="Shut Down", command=self.root.destroy)
        self.icons = []
        flag = ImageTk.PhotoImage(self.image("icons", "start.png"))
        self.icons.append(flag)
        start = tk.Button(self.bar, text=" Start", image=flag, compound="left", padx=4,
                          font=("Tahoma", 10, "bold"), **BTN)
        def open_menu():
            fill_menu()
            menu.update_idletasks()
            menu.tk_popup(start.winfo_rootx(), start.winfo_rooty() - menu.winfo_reqheight())
        start.config(command=open_menu)
        start.pack(side="left", padx=2)
        clock = tk.Label(self.bar, bg=GRAY, relief="sunken", bd=2, padx=8)
        clock.pack(side="right")
        def tick():
            clock.config(text=time.strftime("%H:%M"))
            self.root.after(1000, tick)
        tick()
        self.tasks = tk.Frame(self.bar, bg=GRAY)
        self.tasks.pack(side="left", fill="x", padx=4)
        self.canvas.bind("<Configure>", lambda e: (self.wallpaper(), self.shell.draw()))
        self.root.bind("<F11>", lambda e: None if isinstance(e.widget, tk.Text) else self.toggle_fullscreen())
        self.sound("startup")
        self.watch()

    def snapshot(self):
        return [(p, shell.ant_of(p), shell.icon_path(p) if os.path.isdir(p) else None) for p in self.shell.paths()]

    def refresh(self):
        if self.shell:
            self.seen = self.snapshot()
            self.shell.draw()
        for view in list(self.views.values()):
            view()

    def watch(self):
        """Замечает утилиты и файлы, добавленные через DOS или Windows."""
        try:
            if not self.drag.ghost:
                self.check_usb()
                if self.snapshot() != getattr(self, "seen", None):
                    self.seen = self.snapshot()
                    self.shell.draw()
                for view in list(self.views.values()):
                    view(force=False)
        except OSError:                          # файл пропал во время чтения
            pass
        self.root.after(1500, self.watch)

    def moved(self, source, target):
        """Значок на новом месте не должен вставать на старые координаты."""
        positions = self.config["positions"]
        positions.pop(os.path.relpath(source, self.drive).replace(os.sep, "/"), None)
        self.save()
        self.refresh()

    def wallpaper(self):
        size = self.canvas.winfo_width(), self.canvas.winfo_height()
        self.wall = ImageTk.PhotoImage(self.image("wallpapers", self.config["wallpaper"] + ".png").resize(size))
        self.canvas.delete("wall")
        self.canvas.create_image(0, 0, image=self.wall, anchor="nw", tags="wall")
        self.canvas.tag_lower("wall")

    def sound(self, name):
        # не перебиваем звук видео и проигрывателя
        playing = (self.dos_window and self.dos.playing) or (self.player and self.player.busy())
        if os.name == "nt" and self.config["ui_sounds"] and not playing:
            import winsound
            winsound.PlaySound(os.path.join(ASSETS, "sounds", name + ".wav"),
                               winsound.SND_FILENAME | winsound.SND_ASYNC)

    def launch(self, app, *args):
        try:
            window = app(self, *args)
            if window:
                window.show()
            self.sound("open")
        except Exception as e:
            self.sound("error")
            tk.messagebox.showerror("Error", str(e))

    def open_dos(self):
        if not self.dos_window:
            win = self.dos_window = Window(self, "MS-DOS", 940, 580, on_close=self.close_dos)
            self.dos = self.terminal(win.body)
            win.focus_widget = self.dos.text
            def ended():
                win.close()
                self.dos.clear()
                self.start_program(self.dos, dos.dos_prompt)
            self.dos.on_exit = ended
            self.start_program(self.dos, dos.dos_prompt)
        self.dos_window.show()

    def close_dos(self):
        self.dos.interrupted.set()
        if self.dos.process:
            self.dos.process.kill()

    def open_file(self, path):
        ext = os.path.splitext(path)[1].lower()
        ant = shell.ant_of(path)
        if ant or (ext == ".ant" and os.path.isfile(path)):
            self.launch(shell.run_ant, ant or path)
        elif os.path.isdir(path):
            self.launch(apps.files, path)
        elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".ico"):
            self.launch(apps.picture, path)
        elif ext in dos.AUDIO_EXTENSIONS:
            self.launch(apps.player, path)
        elif ext in (".mp4", ".avi", ".mov", ".mkv", ".webm", ".exe"):
            self.run_in_dos("RUN" if ext == ".exe" else "PLAY", path)
        else:
            self.edit(path)

    def edit(self, path):
        """Текстовые файлы открывает утилита с файлом NOTEPAD.ANT."""
        for _, folder in shell.installed(self):
            ant = shell.ant_of(folder)
            if os.path.basename(ant).lower() == "notepad.ant":
                return self.launch(shell.run_ant, ant, path)
        messagebox.showerror("Error", "No utility with NOTEPAD.ANT in C:\\Utilites.")

    def run_in_dos(self, command, path):
        self.open_dos()
        def send():
            if not self.dos.waiting:
                return self.sound("error")
            if self.usb_root(path):
                dos.current_path[:] = [os.path.dirname(path)]
            else:
                rel = os.path.relpath(os.path.dirname(path), self.drive)
                dos.current_path[:] = [self.drive] + ([] if rel == "." else rel.split(os.sep))
            for char in f"{command} {os.path.basename(path)}":
                self.dos.handle_key("", char)
            self.dos.handle_key("Return", "")
        self.root.after(200, send)

    def set_cursors(self):
        """Курсоры Windows 95 из assets/cursors."""
        self.cursors = {}
        for name in ("arrow", "ibeam", "size", "hand"):
            base = os.path.join(ROOT, "assets", "cursors", name).replace(os.sep, "/")
            if os.name == "nt":
                self.cursors[name] = "{@%s.cur}" % base
            else:
                self.cursors[name] = "{@%s.xbm} {%s_mask.xbm} black white" % (base, base)
        self.root.option_add("*Cursor", self.cursors["arrow"])
        for widget in ("Text", "Entry", "Spinbox"):
            self.root.option_add(f"*{widget}.Cursor", self.cursors["ibeam"])
        self.root.config(cursor=self.cursors["arrow"])

    def usb_root(self, path):
        """Корень флешки, на которой лежит path, или None."""
        return next((r for r, _, _ in self.usb if drives.inside(path, r)), None)

    def check_usb(self):
        known = {r for r, _, _ in self.usb}
        self.usb = drives.removable()
        for drive in self.usb:
            if drive[0] not in known:
                self.launch(apps.usb_window, drive)

    def has_room(self, extra=0, path=None):
        """False и окно с ошибкой, если нет места там, где лежит path (по умолчанию C:)."""
        usb = path and self.usb_root(path)
        if usb:                                    # флешка: только настоящее свободное место
            if drives.usage(usb)[2] >= extra:
                return True
            self.sound("error")
            messagebox.showerror("USB drive is full", "Not enough free space on the USB drive.")
            return False
        if disk.fits(self.drive, extra):
            return True
        self.disk_full()
        return False

    def disk_full(self):
        self.sound("error")
        messagebox.showerror("Disk C: is full", "Not enough space on drive C: (4 GB).\nDelete some files and try again.")

    def set(self, key, value):
        self.config[key] = value
        if key in DOS_KEYS:
            setattr(dos, key, value)
        if key == "wallpaper":
            self.wallpaper()
        self.save()

    def save(self):
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(self.config, f)

if __name__ == "__main__":
    SynteraOS().root.mainloop()

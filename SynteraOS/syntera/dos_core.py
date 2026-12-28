import os
from syntera import disk
from PIL import Image, ImageTk
import numpy as np
import shutil
import cv2
import time
import subprocess
from datetime import datetime
import fnmatch
import sys
import ctypes
import threading
import queue
import tempfile
import wave
import tkinter as tk
from tkinter import font as tkfont

# Базовая директория (где находится скрипт)
base_dir = os.path.abspath(os.path.dirname(__file__))
current_path = [base_dir]
script_name = os.path.basename(__file__)

# Более детальная шкала ASCII
ASCII_CHARS = r"$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\|()1{}[]?-_+~<>i!lI;:,\"^`'. "

# =========================
# НАСТРОЙКИ ВНЕШНЕГО ВИДА
# =========================

WINDOW_TITLE = "MS-DOS Simulator"
BG_COLOR = "#0C0C0C"      # фон, как в консоли Windows
FG_COLOR = "#CCCCCC"      # цвет текста
FONT_FAMILY = "Consolas"  # если такого шрифта нет, берётся системный моноширинный
FONT_SIZE = 12
CURSOR_BLOCK = False      # True: курсор-прямоугольник, False: черта
PADDING = 8               # отступ текста от края окна
MAX_LINES = 9001          # сколько строк хранится для прокрутки

# Экран команды PLAY
PLAY_BG = "#0000AA"       # синий, как в старых BIOS
PLAY_FG = "#FFFFFF"
PIXEL_WIDTH = 320         # "пикселей" по ширине кадра: меньше = крупнее квадраты
COLOR_LEVELS = 8          # уровней на каждый цвет (постеризация): меньше = грубее

# Звук команды PLAY (биткраш в духе первой Mortal Kombat)
SOUND_ENABLED = True      # False: видео без звука
SOUND_VOLUME = 1.0        # громкость: 0.0 - 1.0
BITCRUSH_RATE = 11025     # частота, Гц: меньше = грязнее (44100 = без эффекта)
BITCRUSH_BITS = 8         # разрядность: меньше = больше шума (16 = без эффекта)

# =========================
# ОКНО ТЕРМИНАЛА
# =========================

class Terminal:
    """Окно, которое заменяет консоль: принимает print() и input()."""

    encoding = "utf-8"

    def __init__(self, parent=None):
        if os.name == "nt":
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)  # чёткий шрифт
            except Exception:
                pass

        self.root = parent or tk.Tk()
        self.on_exit = self.root.quit
        self.root.configure(bg=BG_COLOR)

        family = FONT_FAMILY if FONT_FAMILY in tkfont.families() else \
            tkfont.nametofont("TkFixedFont").actual("family")
        self.font = tkfont.Font(family=family, size=FONT_SIZE)

        self.text = tk.Text(
            self.root, bg=BG_COLOR, fg=FG_COLOR, font=self.font, wrap="char",
            bd=0, highlightthickness=0, padx=PADDING, pady=PADDING,
            insertbackground=FG_COLOR, insertwidth=2,
            selectbackground=FG_COLOR, selectforeground=BG_COLOR,
            blockcursor=CURSOR_BLOCK, tabs=(self.font.measure("0") * 8,),
            tabstyle="wordprocessor", insertofftime=500, insertontime=500,
        )
        self.text.pack(fill="both", expand=True)
        self.text.mark_set("input_start", "end-1c")
        self.text.mark_gravity("input_start", "left")

        self.output = queue.Queue()   # от программы к окну
        self.lines = queue.Queue()    # от пользователя к программе
        self.waiting = False          # идёт ли сейчас input()
        self.typeahead = []           # клавиши, нажатые до input()
        self.history = []
        self.history_pos = 0
        self.column_reset = False     # был ли символ \r
        self.interrupted = threading.Event()
        self.process = None           # программа, запущенная через RUN
        self.fullscreen = False
        self.on_audio = None          # открыть звук в отдельном окне
        self.on_disk_full = None
        self.on_ant = None            # открыть утилиту .ANT в отдельном окне
        self.on_video = None          # вызывается перед запуском видео

        # синий экран для PLAY: рисуется поверх терминала, не трогая его текст
        self.screen = tk.Frame(self.root, bg=PLAY_BG)
        label = dict(bg=PLAY_BG, fg=PLAY_FG, font=self.font, pady=PADDING)
        self.title_label = tk.Label(self.screen, **label)
        self.title_label.pack(side="top", fill="x")
        self.status_label = tk.Label(self.screen, **label)
        self.status_label.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(self.screen, bg=PLAY_BG, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=PADDING)
        self.video_area = (1, 1)
        self.video_ready = threading.Event()
        self.frame = None             # свежий кадр: (картинка, подпись)
        self.photo = None
        self.playing = False
        self.last = None              # последний показанный кадр
        self.locked = False           # идёт начальная заставка

        self.text.bind("<Key>", self.on_key)
        self.text.bind("<<Paste>>", self.on_paste)
        self.text.bind("<Button-3>", self.on_paste)
        self.text.bind("<<Cut>>", lambda e: "break")
        self.text.bind("<<PasteSelection>>", lambda e: "break")
        self.text.bind("<Control-MouseWheel>",
                       lambda e: self.zoom(1 if e.delta > 0 else -1))
        self.text.focus_set()
        self.poll()

    # --- вызывается программой (из другого потока) ---

    def write(self, data):
        self.output.put(("text", data))
        return len(data)

    def flush(self):
        pass

    def readline(self):
        self.output.put(("input", None))
        return self.lines.get() + "\n"

    def clear(self):
        self.output.put(("clear", None))

    # --- работа окна ---

    def show_frame(self):
        if not self.playing:
            return
        self.video_area = (self.canvas.winfo_width(), self.canvas.winfo_height())
        frame, self.frame = self.frame, None
        if frame:
            image, status = frame
            self.last = image
            self.photo = ImageTk.PhotoImage(image, master=self.root)
            self.canvas.delete("all")
            self.canvas.create_image(self.video_area[0] // 2,
                                     self.video_area[1] // 2, image=self.photo)
            self.status_label.configure(text=status)

    def poll(self):
        self.show_frame()
        items = []
        while not self.output.empty() and len(items) < 500:
            items.append(self.output.get())

        # очистку в конце пачки откладываем до следующего текста (без мерцания)
        if len(items) == 1 and items[0][0] == "clear":
            self.root.after(30, self.apply, items)
            self.root.after(40, self.poll)
            return
        if items and items[-1][0] == "clear":
            self.output.queue.appendleft(items.pop())

        self.apply(items)
        self.root.after(10, self.poll)

    def apply(self, items):
        for kind, data in items:
            if kind == "text":
                # если программа пишет во время ввода, набранное остаётся после её текста
                typed = ""
                if self.waiting:
                    typed = self.text.get("input_start", "end-1c")
                    self.text.delete("input_start", "end-1c")
                self.put_text(data)
                if self.waiting:
                    self.text.mark_set("input_start", "end-1c")
                    self.text.insert("end-1c", typed)
                    self.text.mark_set("insert", "end-1c")
            elif kind == "clear":
                self.text.delete("1.0", "end")
                self.column_reset = False
            elif kind == "audio":
                self.on_audio(data)
            elif kind == "disk_full":
                self.on_disk_full()
            elif kind == "ant":
                self.on_ant(data)
            elif kind == "video_start":
                if self.on_video:
                    self.on_video()
                boot = data is None            # заставка: чёрный экран без подписей
                self.locked = boot             # пока идёт заставка, клавиши не действуют
                for widget in (self.screen, self.canvas):
                    widget.configure(bg="black" if boot else PLAY_BG)
                if boot:
                    self.title_label.pack_forget()
                    self.status_label.pack_forget()
                else:
                    self.title_label.pack(side="top", fill="x", before=self.canvas)
                    self.status_label.pack(side="bottom", fill="x", before=self.canvas)
                self.title_label.configure(text=f"PLAYING: {data}")
                self.status_label.configure(text="")
                self.canvas.delete("all")
                self.screen.place(x=0, y=0, relwidth=1, relheight=1)
                self.root.update_idletasks()
                self.playing = True
                self.last = None
                self.video_area = (self.canvas.winfo_width(),
                                   self.canvas.winfo_height())
                self.video_ready.set()
            elif kind == "dark":
                self.playing = False
                self.frame = None
                self.canvas.delete("all")
                if self.last:
                    self.fade_out(self.last)
            elif kind == "reveal":
                self.locked = False
                self.text.delete("1.0", "end")
                self.fade_in()
                self.screen.place_forget()
            elif kind == "video_status":
                self.status_label.configure(text=data)
            elif kind == "video_end":
                self.playing = False
                self.frame = self.photo = None
                self.screen.place_forget()
            elif kind == "input":
                self.start_input()
            elif kind == "stop_input":
                self.waiting = False
            elif kind == "exit":
                self.on_exit()
                return

        if items:
            extra = int(self.text.index("end-1c").split(".")[0]) - MAX_LINES
            if extra > 0:
                self.text.delete("1.0", f"{extra + 1}.0")
            self.text.see("end")

    def fade_out(self, image):
        """Долгое затухание последнего кадра заставки."""
        black = Image.new("RGB", image.size)
        start = time.perf_counter()

        def step():
            p = min(1.0, (time.perf_counter() - start) / FADE_OUT)
            self.photo = ImageTk.PhotoImage(Image.blend(image, black, p), master=self.root)
            self.canvas.delete("all")
            self.canvas.create_image(self.video_area[0] // 2, self.video_area[1] // 2, image=self.photo)
            if p < 1:
                self.root.after(30, step)

        step()

    def fade_in(self):
        """Быстрое появление экрана BIOS; текст печатается одновременно."""
        start = time.perf_counter()

        def mix(color, p):                       # от чёрного к цвету
            return "#%02x%02x%02x" % tuple(int(v / 257 * p) for v in self.root.winfo_rgb(color))

        def step():
            p = min(1.0, (time.perf_counter() - start) / FADE_IN)
            self.text.configure(bg=mix(BG_COLOR, p), fg=mix(FG_COLOR, p))
            if p < 1:
                self.root.after(15, step)

        step()

    def put_text(self, data):
        for i, part in enumerate(data.replace("\r\n", "\n").split("\r")):
            if i > 0:
                self.column_reset = True
            if not part:
                continue
            if self.column_reset:
                # \r: пишем поверх текущей строки
                first = part.split("\n")[0]
                end = f"end-1c linestart + {len(first)} chars"
                if self.text.compare(end, ">", "end-1c"):
                    end = "end-1c"  # не трогаем служебный конец поля
                self.text.delete("end-1c linestart", end)
                self.text.insert("end-1c linestart", first)
                part = part[len(first):]
                if part:
                    self.column_reset = False
            self.text.insert("end-1c", part)
        self.text.mark_set("insert", "end-1c")

    # --- ввод с клавиатуры ---

    def start_input(self):
        self.waiting = True
        self.text.mark_set("input_start", "end-1c")
        self.text.mark_set("insert", "end-1c")
        while self.waiting and self.typeahead:
            self.handle_key(*self.typeahead.pop(0))

    def on_key(self, event):
        ctrl = bool(event.state & 0x4)
        key = event.keysym
        # keycode нужен, чтобы сочетания работали и в русской раскладке
        code = event.keycode if os.name == "nt" else None

        if self.locked and key != "F11":     # заставку пропустить нельзя
            return "break"

        if key == "Escape" and self.playing:
            self.interrupted.set()
        elif key == "F11":
            self.toggle_fullscreen()
        elif ctrl and key in ("plus", "equal", "KP_Add"):
            self.zoom(1)
        elif ctrl and key in ("minus", "KP_Subtract"):
            self.zoom(-1)
        elif ctrl and (key.lower() == "c" or code == 67):
            if self.text.tag_ranges("sel"):
                self.root.clipboard_clear()
                self.root.clipboard_append(self.text.get("sel.first", "sel.last"))
                self.text.tag_remove("sel", "1.0", "end")
            else:
                self.interrupted.set()
                if self.process:
                    self.process.kill()
        elif ctrl and (key.lower() == "v" or code == 86):
            self.on_paste()
        elif self.waiting:
            self.handle_key(key, event.char)
        else:
            self.typeahead.append((key, event.char))
        return "break"

    def on_paste(self, event=None):
        try:
            data = self.root.clipboard_get()
        except tk.TclError:
            return "break"
        for char in data.replace("\r\n", "\n"):
            key = "Return" if char == "\n" else ""
            if self.waiting:
                self.handle_key(key, char)
            else:
                self.typeahead.append((key, char))
        return "break"

    def handle_key(self, key, char):
        if self.locked:                # ни Esc, ни Ctrl+C не пропускают заставку
            return
        t = self.text
        t.tag_remove("sel", "1.0", "end")

        if key in ("Return", "KP_Enter"):
            line = t.get("input_start", "end-1c")
            t.insert("end-1c", "\n")
            t.mark_set("insert", "end-1c")
            if line:
                self.history.append(line)
            self.history_pos = len(self.history)
            self.waiting = False
            self.lines.put(line)
        elif key == "BackSpace":
            if t.compare("insert", ">", "input_start"):
                t.delete("insert-1c")
        elif key == "Delete":
            if t.compare("insert", "<", "end-1c"):
                t.delete("insert")
        elif key == "Left":
            if t.compare("insert", ">", "input_start"):
                t.mark_set("insert", "insert-1c")
        elif key == "Right":
            if t.compare("insert", "<", "end-1c"):
                t.mark_set("insert", "insert+1c")
        elif key == "Home":
            t.mark_set("insert", "input_start")
        elif key == "End":
            t.mark_set("insert", "end-1c")
        elif key in ("Up", "Down"):
            step = -1 if key == "Up" else 1
            self.history_pos = max(0, min(len(self.history), self.history_pos + step))
            t.delete("input_start", "end-1c")
            if self.history_pos < len(self.history):
                t.insert("end-1c", self.history[self.history_pos])
            t.mark_set("insert", "end-1c")
        elif key == "Escape":
            t.delete("input_start", "end-1c")
        elif char and (char.isprintable() or char == "\t"):
            t.insert("insert", char)
        t.see("insert")

    # --- вид окна ---

    def zoom(self, step):
        self.font.configure(size=max(6, min(48, self.font.cget("size") + step)))
        self.text.configure(tabs=(self.font.measure("0") * 8,))
        return "break"

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    # --- запуск программ (RUN) ---

    def run_program(self, path):
        """Запускает программу и выводит её текст прямо в это окно."""
        enc = "oem" if os.name == "nt" else "utf-8"
        self.interrupted.clear()
        process = subprocess.Popen(
            [path], cwd=os.path.dirname(path), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, encoding=enc, errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.process = process

        def read_output():
            for char in iter(lambda: process.stdout.read(1), ""):
                self.write(char)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()

        asked = False
        while process.poll() is None:
            if not asked:
                self.output.put(("input", None))
                asked = True
            try:
                line = self.lines.get(timeout=0.1)
            except queue.Empty:
                continue
            asked = False
            try:
                process.stdin.write(line + "\n")
                process.stdin.flush()
            except OSError:
                pass

        reader.join(timeout=1)
        self.process = None
        self.output.put(("stop_input", None))
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, [path])

    # --- старт ---

    def run(self, program):
        sys.stdout = sys.stderr = sys.stdin = self

        def worker():
            program()
            self.output.put(("exit", None))

        threading.Thread(target=worker, daemon=True).start()
        self.root.mainloop()

terminal = None

def get_dir(path_list):
    """Возвращает путь к текущей папке на диске"""
    return os.path.join(*path_list)

def image_to_ascii(file_path, new_width=100):
    """Конвертирует PNG изображение в ASCII"""
    try:
        image = Image.open(file_path).convert("L")
    except Exception as e:
        return f"Error opening image: {e}"

    width, height = image.size
    aspect_ratio = height / width
    new_height = int(aspect_ratio * new_width * 0.55)
    image = image.resize((new_width, new_height))
    image = image.point(lambda x: 0 if x < 50 else (255 if x > 200 else x))

    pixels = image.getdata()
    ascii_str = ""
    for i, pixel in enumerate(pixels):
        ascii_str += ASCII_CHARS[pixel * len(ASCII_CHARS) // 256]
        if (i + 1) % new_width == 0:
            ascii_str += "\n"
    return ascii_str

# =========================
# ДОБАВЛЕННЫЕ ФУНКЦИИ
# =========================

def clear_console():
    terminal.clear()

def frame_to_ascii(frame, new_width=100):
    image = Image.fromarray(frame).convert("L")

    width, height = image.size
    aspect_ratio = height / width
    new_height = int(aspect_ratio * new_width * 0.55)
    image = image.resize((new_width, new_height))

    pixels = image.getdata()
    ascii_str = ""
    for i, pixel in enumerate(pixels):
        ascii_str += ASCII_CHARS[pixel * len(ASCII_CHARS) // 256]
        if (i + 1) % new_width == 0:
            ascii_str += "\n"
    return ascii_str

def play_video_ascii(file_path):
    cap = cv2.VideoCapture(file_path)

    if not cap.isOpened():
        print("Cannot open video file.")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    delay = 1 / fps if fps > 0 else 0.03

    terminal.interrupted.clear()  # Ctrl+C останавливает видео

    try:
        while not terminal.interrupted.is_set():
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            ascii_frame = frame_to_ascii(frame)

            clear_console()
            print(ascii_frame)
            time.sleep(delay)

    finally:
        cap.release()
        clear_console()

def retro_frame(frame, area):
    """Пикселизация и постеризация кадра, вписанного в область area."""
    height, width = frame.shape[:2]
    scale = min(area[0] / width, area[1] / height)
    out_w, out_h = max(1, int(width * scale)), max(1, int(height * scale))

    small_w = min(PIXEL_WIDTH, out_w)
    small_h = max(1, round(small_w * height / width))
    small = cv2.resize(frame, (small_w, small_h), interpolation=cv2.INTER_AREA)

    step = 255 / (COLOR_LEVELS - 1)
    small = (np.round(small / step) * step).astype(np.uint8)

    big = cv2.resize(small, (out_w, out_h), interpolation=cv2.INTER_NEAREST)
    return Image.fromarray(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))

FADE_OUT, FADE_IN = 2.5, 0.35      # секунды

def clean_frame(frame, area):
    """Кадр без эффектов, вписанный в область area."""
    height, width = frame.shape[:2]
    scale = min(area[0] / width, area[1] / height)
    size = max(1, int(width * scale)), max(1, int(height * scale))
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    return Image.fromarray(cv2.cvtColor(cv2.resize(frame, size, interpolation=method), cv2.COLOR_BGR2RGB))

def bitcrush(samples):
    """Понижает частоту и разрядность 16-битного звука (44100 Гц, моно)."""
    hold = max(1, round(44100 / BITCRUSH_RATE))
    crushed = np.repeat(samples[::hold], hold)[:len(samples)].astype(np.int32)

    step = 2 ** (16 - max(1, min(16, BITCRUSH_BITS)))
    crushed = (crushed + step // 2) // step * step

    crushed = crushed * max(0.0, min(1.0, SOUND_VOLUME))
    return np.clip(crushed, -32768, 32767).astype(np.int16)

def prepare_sound(file_path):
    """Достаёт звук из видео и сохраняет обработанный WAV. Возвращает (путь, ошибка)."""
    try:
        import imageio_ffmpeg
    except ImportError:
        return None, "No sound: run  python -m pip install imageio-ffmpeg"

    try:
        result = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", file_path,
             "-vn", "-af", "aresample=async=1:first_pts=0",
             "-ac", "1", "-ar", "44100", "-f", "s16le", "-"],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        samples = np.frombuffer(result.stdout[:len(result.stdout) // 2 * 2], dtype="<i2")
        if not len(samples):
            return None, None  # в видео нет звуковой дорожки

        handle, wav_path = tempfile.mkstemp(suffix=".wav")
        os.close(handle)
        with wave.open(wav_path, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(44100)
            f.writeframes(bitcrush(samples).tobytes())
        return wav_path, None
    except Exception as e:
        return None, f"Sound error: {e}"

def start_sound(wav_path):
    if wav_path and os.name == "nt":
        import winsound
        winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)

def halt_sound():
    """Останавливает звук, не удаляя файл."""
    if os.name == "nt":
        import winsound
        winsound.PlaySound(None, 0)

def stop_sound(wav_path):
    if not wav_path:
        return
    if os.name == "nt":
        import winsound
        winsound.PlaySound(None, 0)
    try:
        os.remove(wav_path)
    except OSError:
        pass

AUDIO_EXTENSIONS = (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac", ".wma")

def play_audio(file_path):
    """PLAY для звуковых файлов: тот же синий экран с таймером."""
    def clock(seconds):
        return f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"

    terminal.interrupted.clear()
    terminal.video_ready.clear()
    terminal.output.put(("video_start", os.path.basename(file_path)))
    terminal.video_ready.wait()

    wav_path = error = None
    try:
        terminal.output.put(("video_status", "LOADING SOUND..."))
        wav_path, error = prepare_sound(file_path)
        if not wav_path:
            error = error or "Cannot play this audio file."
            return
        with wave.open(wav_path, "rb") as f:
            total = f.getnframes() / f.getframerate()
        if not terminal.interrupted.is_set():
            start_sound(wav_path)
        start = time.perf_counter()
        while not terminal.interrupted.is_set():
            passed = time.perf_counter() - start
            if passed >= total:
                break
            terminal.output.put(("video_status", f"{clock(passed)} / {clock(total)}    ESC - stop"))
            terminal.interrupted.wait(min(0.2, total - passed))
    finally:
        stop_sound(wav_path)
        terminal.output.put(("video_end", None))
        clear_console()
        if error:
            print(error)

def play_video(file_path, boot=False):
    """PLAY: настоящее видео на синем экране. boot: заставка на чёрном."""
    cap = cv2.VideoCapture(file_path)

    if not cap.isOpened():
        print("Cannot open video file.")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not 0 < fps <= 240:
        fps = 30
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps

    def clock(seconds):
        return f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"

    terminal.interrupted.clear()
    terminal.video_ready.clear()
    terminal.output.put(("video_start", None if boot else os.path.basename(file_path)))
    terminal.video_ready.wait()

    wav_path = sound_error = None
    try:
        if SOUND_ENABLED:
            terminal.output.put(("video_status", "LOADING SOUND..."))
            wav_path, sound_error = prepare_sound(file_path)
        if not terminal.interrupted.is_set():
            start_sound(wav_path)
        start = time.perf_counter()
        number = 0
        while not terminal.interrupted.is_set():
            ret, frame = cap.read()
            if not ret:
                break

            status = f"{clock(number / fps)} / {clock(total)}    ESC - stop"
            effect = clean_frame if boot else retro_frame      # заставка без эффектов
            terminal.frame = (effect(frame, terminal.video_area), status)
            number += 1

            ahead = start + number / fps - time.perf_counter()
            if ahead > 0:
                terminal.interrupted.wait(ahead)
            else:
                # не успеваем: пропускаем кадры, чтобы видео не замедлялось
                for _ in range(int(-ahead * fps)):
                    if not cap.grab():
                        break
                    number += 1
    finally:
        cap.release()
        stop_sound(wav_path)
        if not boot:                            # после заставки экран остаётся тёмным
            terminal.output.put(("video_end", None))
            clear_console()
        if sound_error:
            print(sound_error)

# =========================
# BIOS SIMULATION
# =========================

def intro():
    """CORE/VIDEOS/BOOT.MP4 с затуханием, две секунды темноты и появление экрана BIOS."""
    path = base_dir
    for name in ("CORE", "VIDEOS", "BOOT.MP4"):       # регистр букв не важен
        found = [n for n in os.listdir(path) if n.upper() == name] if os.path.isdir(path) else []
        path = os.path.join(path, found[0] if found else name)
    terminal.interrupted.clear()
    terminal.video_ready.clear()
    terminal.output.put(("video_start", None))
    terminal.video_ready.wait()
    if os.path.isfile(path):
        play_video(path, boot=True)
    terminal.output.put(("dark", None))
    time.sleep(FADE_OUT + 2)        # затухание и две секунды темноты
    terminal.typeahead.clear()          # клавиши из заставки не должны пропустить BIOS
    terminal.interrupted.clear()
    terminal.output.put(("reveal", None))

def has_room(extra=0):
    """Проверка места для команд MS-DOS."""
    if disk.fits(base_dir, extra):
        return True
    terminal.output.put(("disk_full", None))
    print("Insufficient disk space.")
    return False

def room_for_text(path, text):
    exists = os.path.isfile(path)
    extra = len(text.replace("\n", os.linesep).encode("utf-8")) - (os.path.getsize(path) if exists else 0)
    return (exists and extra <= 0) or has_room(extra)

def bios_animation():
    clear_console()
    bios_lines = [
        "Syntera BIOS Version 1.0.0",
        "Copyright (C) 1998-2026 Syntera Standard Electronics Ltd.",
        "",
        "CPU: Syntera 80386 Processor",
        "Cache: 256 KB",
        "Memory Test: 640 KB OK",
        "Video: VGA Compatible",
        "",
        "Press DEL to enter setup",
        "",
        "Initializing system devices..."
    ]
    
    for line in bios_lines:
        print(line)
        time.sleep(0.5)

    # Симуляция POST (Power-On Self Test)
    post_tests = [
        ("Keyboard", "OK"),
        ("Disk Drives", "OK"),
        ("Floppy Drives", "OK"),
        ("Serial Ports", "OK"),
        ("Parallel Ports", "OK"),
        ("Mouse", "OK"),
    ]
    
    for device, status in post_tests:
        print(f"{device} ... {status}")
        time.sleep(0.3)
    
    sequence = ["", ".", "..", "..."]
    for i in range(20):  # количество циклов можно увеличить
        dots = sequence[i % len(sequence)]
        sys.stdout.write(f"\rStarting boot sequence{dots}   ")
        sys.stdout.flush()
        time.sleep(0.5)
    print("\n")  # переход к следующему шагу после анимации
    time.sleep(1)
    print("PRESS ANY BUTTON TO CONTINUE")
    input("")

def play_music(file_path):
    """Играет MP3 средствами Windows (без библиотеки playsound)."""
    if os.name != "nt":
        return
    winmm = ctypes.windll.winmm

    def mci(command):
        code = winmm.mciSendStringW(command, None, 0, None)
        if code:
            message = ctypes.create_unicode_buffer(256)
            winmm.mciGetErrorStringW(code, message, len(message))
            print(f"Music error {code}: {message.value}")
        return code == 0

    # "type mpegvideo" явно выбирает драйвер, который умеет играть MP3
    if mci(f'open "{file_path}" type mpegvideo alias music'):
        mci("play music wait")
        mci("close music")

def boot_animation():
    boot_video = os.path.join(base_dir, "boot.mp4")

    if os.path.isfile(boot_video):
        play_video_ascii(boot_video)
    else:
        # запасной вариант — текстовая загрузка
        clear_console()
        lines = [
            "Starting MS-DOS...",
            "Loading system files...",
            "Initializing devices...",
            "Checking disk...",
            "Starting command interpreter...",
        ]
        for line in lines:
            print(line)
            time.sleep(0.7)

        # Чёрный экран на 1 секунду
        clear_console()
        print("\n" * 50)
        time.sleep(1)

        # ASCII-текст с эффектом построчной печати
        ascii_text = r"""
 $$$$$$\ $$\     $$\ $$\   $$\ $$$$$$$$\ $$$$$$$$\ $$$$$$$\   $$$$$$\  
$$  __$$\\$$\   $$  |$$$\  $$ |\__$$  __|$$  _____|$$  __$$\ $$  __$$\ 
$$ /  \__|\$$\ $$  / $$$$\ $$ |   $$ |   $$ |      $$ |  $$ |$$ /  $$ |
\$$$$$$\   \$$$$  /  $$ $$\$$ |   $$ |   $$$$$\    $$$$$$$  |$$$$$$$$ |
 \____$$\   \$$  /   $$ \$$$$ |   $$ |   $$  __|   $$ __$$< $$  __$$ |
$$\   $$ |   $$ |    $$ |\$$$ |   $$ |   $$ |      $$ |  $$ |$$ |  $$ |
\$$$$$$  |   $$ |    $$ | \$$ |   $$ |   $$$$$$$$\ $$ |  $$ |$$ |  $$ |
 \______/    \__|    \__|  \__|   \__|   \________|\__|  \__|\__|  \__|

"Explore the world of technology and breakthroughs."

PRESS ANY BUTTON TO CONTINUE
"""
        for line in ascii_text.splitlines():
            print(line)
            time.sleep(0.05)

        # Воспроизведение музыки
        music_path = os.path.join(base_dir, "CORE", "SOUNDS", "MUSIC.MP3")
        if os.path.isfile(music_path):
            threading.Thread(target=play_music, args=(music_path,), daemon=True).start()

        time.sleep(12)
        input("")
        clear_console()

# =========================
# DOS PROMPT
# =========================

def dos_prompt():
    global current_path
    while True:
        rel_path = os.path.relpath(get_dir(current_path), base_dir)
        prompt = "C:\\" + rel_path + ">" if rel_path != "." else "C:\\>"
        command = input(prompt + " ").strip()
        if not command:
            continue

        parts = command.split()
        cmd = parts[0].upper()

        if cmd == "EXIT":
            print("Exiting DOS simulation.")
            break

        elif cmd == "DIR":
            path = get_dir(current_path)
            filter_mask = parts[1] if len(parts) > 1 else "*"
            try:
                entries = sorted(os.listdir(path))
                for name in entries:
                    if name == script_name:
                        continue
                    if not fnmatch.fnmatch(name, filter_mask):
                        continue
                    full_path = os.path.join(path, name)
                    stat = os.stat(full_path)
                    modified_time = datetime.fromtimestamp(stat.st_mtime)
                    date_str = modified_time.strftime("%d/%m/%Y")
                    time_str = modified_time.strftime("%H:%M")
                    if os.path.isdir(full_path):
                        size_str = "<DIR>".ljust(12)
                    else:
                        size_str = f"{stat.st_size} bytes".rjust(12)
                    print(f"{date_str}  {time_str}    {size_str}   {name}")
            except FileNotFoundError:
                print("Folder not found.")

        elif cmd == "PLAY":
            if len(parts) < 2:
                print("Usage: PLAY <video_or_audio_file>")
                continue

            video_path = os.path.join(get_dir(current_path), " ".join(parts[1:]))

            if not os.path.isfile(video_path):
                print("File not found.")
            elif video_path.lower().endswith(AUDIO_EXTENSIONS):
                if terminal.on_audio:
                    terminal.output.put(("audio", video_path))
                else:
                    play_audio(video_path)
            else:
                play_video(video_path)

        elif cmd == "RUN":
            if len(parts) < 2:
                print("Usage: RUN <executable>")
                continue

            exe_path = os.path.join(get_dir(current_path), command[len(parts[0]):].strip())

            if os.path.isfile(exe_path):
                if exe_path.lower().endswith(".exe"):
                    print("""
WARNING!

THIS FILE IS EXECUTABLE FILE OF THE OPERATING SYSTEM NAMED "WINDOWS".

THE WINDOWS IS DIFFERENT OPERATING SYSTEM AND WHEN YOU RUN THIS FILE, YOU RISK DAMAGING YOUR HARD RIVE DUE TO A MISMATCH BETWEEN THE FILE AND THE OPERATING SYSTEM.

THIS FILE CAN DAMAGE YOUR DISK, HARD DRIVE, ETC.

IF YOU WANT TO OPEN THIS FILE, TYPE "Y", IF YOU WANT TO NOT OPEN THIS FILE, TYPE "N"

THANK YOU FOR READING!
""")
                    choice = input("Enter Y or N: ").strip().upper()
                    if choice == "Y":
                        try:
                            terminal.run_program(exe_path)
                        except subprocess.CalledProcessError as e:
                            print(f"Error running executable: {e}")
                        except Exception as e:
                            print(f"Unexpected error: {e}")
                    else:
                        print("Execution cancelled by user.")

                elif exe_path.lower().endswith(".ant"):
                    with open(exe_path, "rb") as f:
                        is_program = f.read(2) == b"MZ"
                    if not is_program and terminal.on_ant:    # утилита на Python открывает окно
                        terminal.output.put(("ant", exe_path))
                        continue
                    try:
                        terminal.run_program(exe_path)
                    except subprocess.CalledProcessError as e:
                        print(f"Error running executable: {e}")
                    except Exception as e:
                        print(f"Unexpected error: {e}")

                else:
                    print("Executable file not found.")
            else:
                print("Executable file not found.")

        elif cmd == "CD":
            if len(parts) < 2:
                print("Usage: CD <folder>")
                continue
            folder_name = command[len(parts[0]):].strip()
            if folder_name == "..":
                if len(current_path) > 1:
                    current_path.pop()
                else:
                    print("Already at root directory.")
            else:
                folder_path = os.path.join(get_dir(current_path), folder_name)
                if os.path.isdir(folder_path):
                    current_path.append(folder_name)
                else:
                    print("Folder not found.")

        elif cmd == "MKDIR":
            if len(parts) < 2:
                print("Usage: MKDIR <folder_name>")
            else:
                folder_path = os.path.join(get_dir(current_path), parts[1])
                if not has_room():
                    continue
                try:
                    os.makedirs(folder_path, exist_ok=True)
                    print(f"Folder '{parts[1]}' created.")
                except Exception as e:
                    print(f"Error creating folder: {e}")

        elif cmd == "TYPE":
            if len(parts) < 2:
                print("Usage: TYPE <file>")
                continue
            file_path = os.path.join(get_dir(current_path), parts[1])
            if os.path.isfile(file_path):
                if file_path.lower().endswith(".png"):
                    print(image_to_ascii(file_path))
                else:
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            print(f.read())
                    except Exception as e:
                        print(f"Error reading file: {e}")
            else:
                print("File not found.")

        elif cmd == "CREATE":
            if len(parts) < 2:
                print("Usage: CREATE <file_name>")
                continue
            file_path = os.path.join(get_dir(current_path), parts[1])
            if not os.path.isfile(file_path) and not has_room():
                continue
            try:
                print("Enter text (empty line to finish):")
                text = ""
                while True:
                    line = input()
                    if line == "":
                        break
                    text += line + "\n"
                if not room_for_text(file_path, text):
                    continue
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(text)
                print(f"File '{parts[1]}' created.")
            except Exception as e:
                print(f"Error creating file: {e}")
                

        elif cmd == "CLS":
            clear_console()

        elif cmd == "MEM":

            total_mem = 640 * 1024  # классическая DOS-память
            used_mem = 123456       # фиктивное значение
            free_mem = total_mem - used_mem
            print(f"Total Memory: {total_mem} bytes")
            print(f"Used Memory:  {used_mem} bytes")
            print(f"Free Memory:  {free_mem} bytes")

        elif cmd == "VER":
            print("MS-DOS Simulator 6.22")

        elif cmd == "DATE":
            now = datetime.now()
            print("Current Date:", now.strftime("%d/%m/%Y"))

        elif cmd == "TIME":
            now = datetime.now()
            print("Current Time:", now.strftime("%H:%M:%S"))    
        
        elif cmd == "COPY":
            if len(parts) < 3:
                print("Usage: COPY <source> <destination>")
                continue
            src = os.path.join(get_dir(current_path), parts[1])
            dst = os.path.join(get_dir(current_path), parts[2])
            if os.path.exists(src) and not has_room(disk.size(src)):
                continue
            try:
                if os.path.isfile(src):
                    shutil.copy2(src, dst)
                elif os.path.isdir(src):
                    shutil.copytree(src, dst)
                else:
                    print("Source not found.")
                    continue
                print(f"'{parts[1]}' copied to '{parts[2]}'.")
            except Exception as e:
                print(f"Error copying: {e}")

        elif cmd == "BIOS":
                print("Syntera BIOS Version 1.0.0")
                print("Copyright (C) 1998-2026 Syntera Standard Electronics Ltd.")
                print("")
                print("CPU: Syntera 80386 Processor")
                print("Cache: 256 KB")
                print("Memory Test: 640 KB OK")
                print("Video: VGA Compatible")
                print("")      

        elif cmd == "EDIT":
            if len(parts) < 2:
                print("Usage: EDIT <file_name>")
                continue

            file_path = os.path.join(get_dir(current_path), parts[1])
            if not os.path.isfile(file_path):
                print("File not found.")
                continue

            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()

                print("Editing file. Commands: ':w' to save, ':q' to quit, 'd <num>' to delete a line.")
                for i, line in enumerate(lines):
                    print(f"{i+1}: {line.rstrip()}")

                new_lines = lines.copy()
                while True:
                    cmd_line = input().strip()
                    cmd_upper = cmd_line.upper()

                    if cmd_upper == ":W":
                        if not room_for_text(file_path, "".join(new_lines)):
                            continue
                        with open(file_path, "w", encoding="utf-8") as f:
                            f.writelines(new_lines)
                        print(f"File '{parts[1]}' saved.")
                        break
                    elif cmd_upper == ":Q":
                        print("Exit without saving.")
                        break
                    elif cmd_line.startswith("d "):
                        # удаление строки по номеру
                        try:
                            num = int(cmd_line.split()[1])
                            if 1 <= num <= len(new_lines):
                                removed = new_lines.pop(num - 1)
                                print(f"Deleted line {num}: {removed.rstrip()}")
                                # показываем обновлённый текст
                                for i, line in enumerate(new_lines):
                                    print(f"{i+1}: {line.rstrip()}")
                            else:
                                print("Invalid line number.")
                        except ValueError:
                            print("Usage: d <line_number>")
                    else:
                        new_lines.append(cmd_line + "\n")

            except Exception as e:
                print(f"Error editing file: {e}")   

        elif cmd == "CHKDSK":
            # Используем текущий каталог, если аргумента нет
            path = get_dir(current_path) if len(parts) < 2 else os.path.join(get_dir(current_path), parts[1])

            if not os.path.isdir(path):
                print("The system cannot find the path specified.")
                continue

            try:
                total_files = 0
                total_dirs = 0
                total_size = 0

                for root, dirs, files in os.walk(path):
                    total_dirs += len(dirs)
                    total_files += len(files)
                    for f in files:
                        total_size += os.path.getsize(os.path.join(root, f))

                free_bytes = shutil.disk_usage(path).free

                print(f"Volume in drive C has no label.")
                print(f"Volume Serial Number is 1A2B-3C4D\n")
                print(f"Directory of C:\n")
                print(f"{total_files} File(s)    {total_size} bytes")
                print(f"{total_dirs} Dir(s)     {free_bytes} bytes free")

            except Exception as e:
                print(f"Error checking disk: {e}")
             

        elif cmd == "DEL":
            if len(parts) < 2:
                print("Usage: DEL <name>")
                continue
            target = os.path.join(get_dir(current_path), parts[1])
            drive = os.path.realpath(base_dir)
            if not os.path.realpath(target).startswith(drive + os.sep):
                print("Access denied.")
                continue
            try:
                if os.path.isfile(target):
                    os.remove(target)
                    print(f"File '{parts[1]}' deleted.")
                elif os.path.isdir(target):
                    shutil.rmtree(target)
                    print(f"Folder '{parts[1]}' deleted.")
                else:
                    print("File or folder not found.")
            except Exception as e:
                print(f"Error deleting: {e}")

        elif cmd == "HELP":
            print("Available commands: DIR, CD, MKDIR, TYPE, CREATE, CLS, MEM, VER, DATE, TIME, COPY, EDIT, BIOS, CHKDSK, DEL, PLAY, RUN, HELP, EXIT")

        else:
            print(f"Unknown command: {cmd}")

def main():
    bios_animation()
    boot_animation()
    dos_prompt()

if __name__ == "__main__":
    terminal = Terminal()

    # Как и раньше: разворачиваем окно и через 1 секунду включаем fullscreen (F11)
    if os.name == "nt":
        terminal.root.state("zoomed")
    terminal.root.after(1000, terminal.toggle_fullscreen)

    terminal.run(main)

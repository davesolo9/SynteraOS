"""Синий экран: на диске C: больше данных, чем он вмещает."""
import os
import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageTk
from . import disk

BLUE = "#000082"

def report(drive, used):
    largest = sorted(disk.files(drive), reverse=True)[:3]
    lines = [
        "A problem has been detected and SynteraOS has been halted to protect your data.", "",
        "DISK_CAPACITY_EXCEEDED", "",
        "Drive C: holds more data than it can store. The system cannot start safely.", "",
        "What to do: remove files from drive C: from outside SynteraOS",
        "(folder My Computer\\C_DRIVE on the host computer) until it is 4 GB or less.",
        "This screen cannot be closed. SynteraOS will restart automatically.", "",
        "Technical information:", "",
        f"*** STOP: 0x000000C4 (0x{used:012X}, 0x{disk.CAPACITY:012X}, 0x{used - disk.CAPACITY:012X})", "",
        "Cause:        files were written to drive C: bypassing the SynteraOS space check",
        "Failed check: boot-time volume capacity verification",
        f"Volume:       C: (Local Disk)",
        f"Capacity:     {disk.CAPACITY:,} bytes (4.0 GB)",
        f"Used:         {used:,} bytes ({disk.readable(used)})",
        f"Excess:       {used - disk.CAPACITY:,} bytes ({disk.readable(used - disk.CAPACITY)})", "",
        "Largest files:"]
    for n, path in largest:
        name = "C:\\" + os.path.relpath(path, drive).replace(os.sep, "\\")
        if len(name) > 58:
            name = "C:\\..." + name[-52:]
        lines.append(f"  {name}  -  {disk.readable(n)}")
    return lines

def show(root, drive, used, on_fixed):
    """Держится, пока диск переполнен; потом вызывает on_fixed."""
    state = {"used": used, "lines": report(drive, used)}
    font_path = os.path.join(drive, "CORE", "FONTS", "MAIN_FONT.OTF")
    canvas = tk.Canvas(root, bg=BLUE, highlightthickness=0, cursor="none")
    canvas.pack(fill="both", expand=True)

    def draw(e=None):
        width, height = max(200, canvas.winfo_width()), max(150, canvas.winfo_height())
        scale = min(width / 800, height / 600)
        try:
            font = ImageFont.truetype(font_path, max(8, int(17 * scale)))
        except OSError:                                  # шрифт удалён
            font = ImageFont.load_default(max(8, int(16 * scale)))
        image = Image.new("RGB", (width, height), BLUE)
        pen = ImageDraw.Draw(image)
        pen.fontmode = "1"                               # без сглаживания
        bold = max(1, round(scale))
        for i, line in enumerate(state["lines"]):
            x, y = int(24 * scale), int((20 + i * 19.5) * scale)
            for shift in range(bold + 1):                # жирное начертание
                pen.text((x + shift, y), line, font=font, fill="white")
        canvas.image = ImageTk.PhotoImage(image, master=root)
        canvas.delete("all")
        canvas.create_image(0, 0, image=canvas.image, anchor="nw")

    canvas.bind("<Configure>", draw)
    root.protocol("WM_DELETE_WINDOW", lambda: None)      # крестик и Alt+F4 не действуют

    def check():
        now = disk.size(drive)
        if now <= disk.CAPACITY:
            root.protocol("WM_DELETE_WINDOW", root.destroy)
            root.attributes("-fullscreen", False)
            canvas.destroy()
            return on_fixed()
        if now != state["used"]:                         # часть файлов уже убрали
            state["used"], state["lines"] = now, report(drive, now)
            draw()
        root.after(2000, check)

    root.attributes("-fullscreen", True)
    root.focus_force()
    root.after(2000, check)

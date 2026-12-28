"""Значки в духе Windows 95: пиксельная графика, 16 цветов VGA, свет слева сверху."""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icons")
K, W, S, G = "#000000", "#FFFFFF", "#C0C0C0", "#808080"
NAVY, BLUE, TEAL, CYAN = "#000080", "#0000FF", "#008080", "#00FFFF"
MAROON, RED, GREEN, LIME = "#800000", "#FF0000", "#008000", "#00FF00"
OLIVE, YELLOW = "#808000", "#FFFF00"

def canvas(n=32):
    img = Image.new("RGBA", (n, n))
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    return img, d

def box(d, x0, y0, x1, y1, face=S, light=W, dark=K, mid=G):
    """Объёмный блок: светлые верх и лево, тёмные низ и право."""
    d.rectangle((x0, y0, x1, y1), fill=face)
    d.line((x0, y1, x0, y0, x1, y0), fill=light)
    d.line((x0 + 1, y1 - 1, x1 - 1, y1 - 1, x1 - 1, y0 + 1), fill=mid)
    d.line((x0, y1, x1, y1, x1, y0), fill=dark)

def save(img, name, scale=1):
    img.resize((img.width * scale,) * 2, Image.NEAREST).save(os.path.join(OUT, name + ".png"))

def files():                                   # компьютер: монитор и системный блок
    img, d = canvas()
    box(d, 4, 1, 27, 19)
    d.rectangle((7, 4, 24, 16), fill=TEAL)
    d.line((7, 16, 7, 4, 24, 4), fill=K)
    d.line((8, 16, 24, 16, 24, 5), fill=W)
    d.line((10, 7, 15, 7), fill=CYAN); d.line((10, 9, 12, 9), fill=CYAN)
    box(d, 12, 20, 19, 22)
    box(d, 1, 23, 30, 30)
    d.line((17, 26, 27, 26), fill=K); d.line((17, 27, 27, 27), fill=W)
    d.rectangle((4, 26, 5, 27), fill=LIME)
    return img

def dos():                                     # окно с командной строкой
    img, d = canvas()
    box(d, 1, 3, 30, 28)
    d.rectangle((3, 5, 28, 8), fill=NAVY)
    for x in (20, 23, 26):
        d.rectangle((x, 6, x + 1, 7), fill=S)
    d.rectangle((3, 10, 28, 26), fill=K)
    # "C:\>_" по пикселям
    d.line((8, 13, 6, 13, 5, 14, 5, 17, 6, 18, 8, 18), fill=W)
    d.point([(11, 14), (11, 17)], fill=W)
    d.line((14, 13, 18, 18), fill=W)
    d.line((20, 13, 23, 15, 20, 18), fill=W)
    d.line((22, 21, 26, 21), fill=W)
    return img

def notepad():                                 # блокнот на пружине
    img, d = canvas()
    d.rectangle((8, 5, 27, 31), fill=G)
    d.rectangle((6, 4, 25, 29), fill=W, outline=K)
    d.rectangle((7, 5, 24, 8), fill=CYAN)
    d.line((7, 9, 24, 9), fill=TEAL)
    for y in range(13, 28, 3):
        d.line((9, y, 22 if y < 25 else 17, y), fill=NAVY)
    for x in range(8, 25, 4):
        d.rectangle((x, 1, x + 1, 6), fill=S)
        d.line((x + 2, 2, x + 2, 6), fill=K)
        d.point((x, 1), fill=W)
    return img

def paint():                                   # палитра и кисть
    img, d = canvas()
    d.ellipse((1, 7, 28, 30), fill=OLIVE, outline=K)
    d.ellipse((1, 6, 27, 28), fill=YELLOW, outline=K)
    d.ellipse((17, 19, 22, 23), fill=OLIVE, outline=K)
    for x, y, c in ((5, 13, RED), (10, 9, BLUE), (17, 9, LIME), (5, 20, W), (10, 23, MAROON)):
        d.rectangle((x, y, x + 3, y + 2), fill=c, outline=K)
    d.line((29, 2, 18, 13), fill=K, width=4)
    d.line((29, 2, 19, 12), fill=MAROON, width=2)
    d.polygon([(19, 11), (21, 13), (18, 16), (16, 14)], fill=S, outline=K)
    d.polygon([(16, 15), (18, 17), (13, 20), (12, 19)], fill=NAVY, outline=K)
    return img

def calc():
    img, d = canvas()
    box(d, 5, 1, 27, 30)
    d.rectangle((8, 4, 24, 10), fill="#00FF00", outline=K)
    d.line((17, 7, 18, 7), fill=K); d.line((21, 6, 21, 8), fill=K)
    for row, y in enumerate((13, 17, 21, 25)):
        for col, x in enumerate((8, 12, 16, 21)):
            face = RED if col == 3 and row == 0 else NAVY if col == 3 else S
            box(d, x, y, x + 3, y + 3, face=face, mid=face)
    return img

def settings():                                # панель с ползунками и отвёртка
    img, d = canvas()
    box(d, 1, 4, 25, 27)
    d.rectangle((3, 6, 23, 9), fill=NAVY)
    for x, y, c in ((6, 19, RED), (12, 13, LIME), (18, 21, BLUE)):
        d.line((x, 12, x, 24), fill=K); d.line((x + 1, 12, x + 1, 24), fill=W)
        box(d, x - 2, y, x + 3, y + 3, face=c, mid=c)
    d.line((21, 20, 29, 28), fill=K, width=5)
    d.line((21, 20, 28, 27), fill=YELLOW, width=2)
    d.line((15, 14, 21, 20), fill=K, width=3)
    d.line((15, 14, 21, 20), fill=S, width=1)
    return img

def drive():                                   # жёсткий диск
    img, d = canvas()
    d.polygon([(2, 15), (8, 9), (29, 9), (23, 15)], fill=W, outline=K)
    box(d, 2, 15, 23, 24)
    d.polygon([(23, 15), (29, 9), (29, 18), (23, 24)], fill=G, outline=K)
    for x in range(5, 15, 3):
        d.line((x, 18, x, 21), fill=K)
    d.rectangle((18, 19, 20, 20), fill=LIME)
    return img

def browser():                                 # глобус
    img, d = canvas()
    d.ellipse((2, 2, 29, 29), fill=BLUE, outline=K)
    d.polygon([(7, 7), (14, 5), (16, 11), (11, 15), (6, 13)], fill=GREEN)
    d.polygon([(17, 16), (24, 14), (27, 19), (21, 26), (18, 22)], fill=GREEN)
    d.ellipse((9, 2, 22, 29), outline=CYAN)
    d.line((2, 15, 29, 15), fill=CYAN)
    return img

def folder():
    img, d = canvas(16)
    d.polygon([(1, 4), (2, 2), (6, 2), (7, 4), (14, 4), (14, 13), (1, 13)], fill=YELLOW, outline=OLIVE)
    d.line((2, 5, 13, 5), fill=W); d.line((2, 5, 2, 12), fill=W)
    d.line((1, 14, 15, 14, 15, 5), fill=K)
    return img

def document():
    img, d = canvas(16)
    d.polygon([(3, 1), (10, 1), (13, 4), (13, 14), (3, 14)], fill=W, outline=K)
    d.line((10, 1, 10, 4, 13, 4), fill=K)
    for y in (6, 8, 10, 12):
        d.line((5, y, 11, y), fill=G)
    return img

def start():                                   # свой знак Syntera: кубик
    img, d = canvas(16)
    d.polygon([(8, 1), (14, 4), (8, 7), (2, 4)], fill=CYAN, outline=K)
    d.polygon([(2, 4), (8, 7), (8, 14), (2, 11)], fill=BLUE, outline=K)
    d.polygon([(14, 4), (8, 7), (8, 14), (14, 11)], fill=NAVY, outline=K)
    return img

def app():                                     # значок утилиты без своей картинки
    img, d = canvas()
    box(d, 2, 4, 29, 27)
    d.rectangle((4, 6, 27, 10), fill=NAVY)
    d.rectangle((4, 12, 27, 25), fill=W)
    box(d, 11, 15, 20, 22, face=TEAL, mid=TEAL)
    return img

UTILITIES = os.path.join(OUT, "..", "..", "My Computer", "C_DRIVE", "Utilites")

def main():
    os.makedirs(OUT, exist_ok=True)
    for make, name in ((dos, "MS-DOS"), (files, "My Computer"), (notepad, "Notepad"),
                       (paint, "Paint"), (calc, "Calculator"), (settings, "Settings"), (browser, "Syntera Explorer")):
        icons = os.path.join(UTILITIES, "..", "Desktop", name, "Icons")
        for target in (icons, os.path.join(UTILITIES, name, "Icons")):
            if os.path.isdir(target):
                make().save(os.path.join(target, "icon.png"))
    for make in (folder, document, start, app, drive):
        save(make(), make.__name__)

if __name__ == "__main__":
    main()

"""Создаёт обои, значки и звуки в папке assets."""
import os, random, wave
import numpy as np
from PIL import Image, ImageDraw
import make_icons

A = os.path.join(os.path.dirname(__file__), "..", "assets")

def wallpaper(name, top, bottom, hills):
    w, h = 1920, 1080
    t = np.linspace(0, 1, h)[:, None, None]
    sky = (np.array(top) * (1 - t) + np.array(bottom) * t).repeat(w, 1).astype(np.uint8)
    img = Image.fromarray(sky).convert("RGBA")
    layer = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(layer)
    if hills:
        d.ellipse((-500, 720, 1300, 1900), fill=(70, 170, 40, 255))
        d.ellipse((600, 800, 2500, 1900), fill=(130, 205, 50, 255))
    for x in range(3):
        d.arc((-300, 150 + x * 70, 2200, 1300), 200, 330, fill=(255, 255, 255, 60), width=18)
    random.seed(7)
    for _ in range(35):
        x, y, r = random.randrange(w), random.randrange(h), random.randrange(12, 80)
        d.ellipse((x-r, y-r, x+r, y+r), fill=(255, 255, 255, 30), outline=(255, 255, 255, 150), width=2)
        d.ellipse((x-r//2, y-r*2//3, x, y-r//3), fill=(255, 255, 255, 170))
    Image.alpha_composite(img, layer).convert("RGB").save(f"{A}/wallpapers/{name}.png")

def sound(name, notes, length):
    t = np.arange(int(22050 * length)) / 22050
    parts = [np.sin(2 * np.pi * f * t) * np.exp(-4 * t / length) for f in notes]
    step = int(22050 * length / 3)
    out = np.zeros(len(t) + step * len(parts))
    for i, p in enumerate(parts):
        out[i*step:i*step+len(p)] += p
    with wave.open(f"{A}/sounds/{name}.wav", "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(22050)
        f.writeframes((out / np.abs(out).max() * 9000).astype("<i2").tobytes())

wallpaper("aero", (20, 110, 220), (190, 240, 255), True)
wallpaper("ocean", (0, 40, 110), (0, 190, 200), False)
wallpaper("classic", (0, 128, 128), (0, 128, 128), False)
make_icons.main()
pass  # startup.wav свой, не перезаписываем
sound("open", [660, 880], 0.12)
sound("error", [220, 180], 0.3)

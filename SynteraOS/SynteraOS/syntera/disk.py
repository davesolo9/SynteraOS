"""Объём диска C:."""
import os

CAPACITY = 4 * 1024 ** 3        # 4 ГБ

def files(folder):
    """[(размер, путь)] всех файлов внутри folder; сам файл тоже подходит."""
    if os.path.isfile(folder):
        return [(os.path.getsize(folder), folder)]
    found = []
    for base, _, names in os.walk(folder):
        for name in names:
            try:
                path = os.path.join(base, name)
                found.append((os.path.getsize(path), path))
            except OSError:
                pass
    return found

def size(path):
    return sum(s for s, _ in files(path))

def fits(drive, extra=0):
    """Можно ли добавить ещё extra байт. На заполненный диск нельзя добавить даже папку."""
    used = size(drive)
    return used < CAPACITY and used + extra <= CAPACITY

def readable(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            if unit == "GB":                  # вниз до сотых: 3.97 не должно стать 4.0
                return f"{int(n * 100) / 100:.2f} GB"
            return f"{n:.1f} {unit}" if unit == "MB" else f"{n:.0f} {unit}"
        n /= 1024

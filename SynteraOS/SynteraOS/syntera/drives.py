"""Настоящие флешки компьютера. Файлы читаются прямо с них, без копирования."""
import ctypes, getpass, os, shutil

def removable():
    """[(корень, название, файловая система)] вставленных флешек."""
    found = []
    if os.name == "nt":
        kernel = ctypes.windll.kernel32
        kernel.SetErrorMode(1)                       # без окон «вставьте диск»
        mask = kernel.GetLogicalDrives()
        for i in range(26):
            letter = chr(65 + i)
            root = letter + ":\\"
            if not mask >> i & 1 or kernel.GetDriveTypeW(root) != 2:     # 2 = съёмный
                continue
            label, system = ctypes.create_unicode_buffer(261), ctypes.create_unicode_buffer(261)
            if kernel.GetVolumeInformationW(root, label, 261, None, None, None, system, 261):
                found.append((root, f"{label.value or 'USB Drive'} ({letter}:)", system.value))
    else:                                            # Linux
        for base in ("/media/" + getpass.getuser(), "/run/media/" + getpass.getuser()):
            if os.path.isdir(base):
                found += [(os.path.join(base, n), n, "") for n in sorted(os.listdir(base))
                          if os.path.ismount(os.path.join(base, n))]
    return found

def usage(root):
    """(занято, всего, свободно) по данным самого накопителя."""
    try:
        u = shutil.disk_usage(root)
        return u.used, u.total, u.free
    except OSError:                                  # флешку вынули
        return 0, 0, 0

def inside(path, root):
    path, root = (os.path.normcase(os.path.abspath(p)) for p in (path, root))
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)

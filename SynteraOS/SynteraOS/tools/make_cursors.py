"""Рисует курсоры в стиле Windows 95: python tools/make_cursors.py"""
import os, struct

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "cursors")

# X чёрный, . белый, пробел прозрачный
ARROW = """X
XX
X.X
X..X
X...X
X....X
X.....X
X......X
X.......X
X........X
X.....XXXXX
X..X..X
X.X X..X
XX  X..X
X    X..X
     X..X
      X..X
      X..X
       XX"""
IBEAM = "\n".join(["XXX XXX", "   X"] + ["   X"] * 12 + ["   X", "XXX XXX"])
SIZE = """XXXXXXX
X.....X
X....X
X...X
X..X.X
X.X X.X
XX   X.X
      X.X   XX
       X.X X.X
        X.X..X
         X...X
        X....X
       X.....X
       XXXXXXX"""
HAND = """     XX
    X..X
    X..X
    X..X
    X..XXX
    X..X..XXX
    X..X..X..XX
XXX X..X..X..X.X
X..XX........X.X
X...X..........X
 X..X..........X
  X.X..........X
  X............X
   X...........X
    X.........X
    X.........X
     XXXXXXXXXX"""
SHAPES = {"hand": (HAND, (5, 0)), "arrow": (ARROW, (0, 0)), "ibeam": (IBEAM, (3, 8)), "size": (SIZE, (7, 7))}

def pixels(art):
    rows = art.split("\\n") if "\\n" in art else art.splitlines()
    return [[(rows[y] if y < len(rows) else "").ljust(32)[x] for x in range(32)] for y in range(32)]

def write_cur(path, grid, hot):
    colors = {"X": b"\0\0\0\xff", ".": b"\xff\xff\xff\xff", " ": b"\0\0\0\0"}
    image = b"".join(colors[c] for row in reversed(grid) for c in row)
    mask = b"".join(int("".join("1" if c == " " else "0" for c in row), 2).to_bytes(4, "big")
                    for row in reversed(grid))
    data = struct.pack("<IiiHHIIiiII", 40, 32, 64, 1, 32, 0, 0, 0, 0, 0, 0) + image + mask
    with open(path, "wb") as f:
        f.write(struct.pack("<HHHBBBBHHII", 0, 2, 1, 32, 32, 0, 0, *hot, len(data), 22) + data)

def write_xbm(path, grid, hot, wanted):                  # для Linux
    values = [sum(1 << i for i in range(8) if row[x + i] in wanted)
              for row in grid for x in range(0, 32, 8)]
    with open(path, "w") as f:
        f.write(f"#define c_width 32\n#define c_height 32\n#define c_x_hot {hot[0]}\n#define c_y_hot {hot[1]}\n"
                "static unsigned char c_bits[] = { %s };\n" % ", ".join(map(str, values)))

def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (art, hot) in SHAPES.items():
        grid, base = pixels(art), os.path.join(OUT, name)
        write_cur(base + ".cur", grid, hot)
        write_xbm(base + ".xbm", grid, hot, "X")
        write_xbm(base + "_mask.xbm", grid, hot, "X.")

if __name__ == "__main__":
    main()

"""Compiler: python tools/antc.py program.py "My Computer/C_DRIVE/Utilites/Name" """
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from syntera.antvm import compile_source

if len(sys.argv) != 3:
    sys.exit(__doc__)
source, folder = sys.argv[1:]
with open(source, encoding="utf-8-sig") as f:
    data = compile_source(f.read())
os.makedirs(os.path.join(folder, "Icons"), exist_ok=True)
target = os.path.join(folder, os.path.splitext(os.path.basename(source))[0].upper() + ".ANT")
with open(target, "wb") as f:
    f.write(data)
print("Done:", target)

SynteraOS
Start: start.bat (or: pip install -r requirements.txt, then python main.py).
My Computer\C_DRIVE is drive C:. In the My Computer window it is shown as a
disk with used and free space; it cannot be deleted. You can put your files there:
  CORE\VIDEOS\BOOT.MP4     intro video before the BIOS screen (optional, cannot be skipped)
  boot.mp4                 ASCII video after the BIOS screen (optional)
  CORE\SOUNDS\MUSIC.MP3    boot music (optional)
  VIDEO\                   videos, open by double click or the PLAY command
  sounds and music         WAV, MP3, OGG, FLAC, M4A, AAC, WMA open in the Player window
After the BIOS and logo press Enter to get the desktop.
Files in assets\ can be replaced; tools\make_assets.py creates them again.

UTILITIES
Each utility is a folder in C:\Utilites:

  My Computer\C_DRIVE\Utilites\My Program\
      PROGRAM.ANT          the program
      Icons\icon.png       icon (PNG, ICO, BMP, GIF, JPG; 32x32 is best)

A utility in C:\Utilites appears in the Start menu only. To show it on the
desktop, move its folder to C:\Desktop. Standard utilities are in both folders.
The Start menu shows identical copies only once.
No restart is needed. The name is taken from the folder name.

An .ANT file can be:
  1) a Windows program: build an .exe and rename it to .ANT. A windowed program
     opens in a normal Windows window, a console program runs in MS-DOS.
  2) an ANT1 program (own binary format), its window opens inside SynteraOS.
     Write timer.py with a run(os_) function and compile it:
       python tools\antc.py timer.py "My Computer\C_DRIVE\Utilites\Timer"
     Sources of the standard utilities are in the src folder.
     Not supported: class, yield, async, decorators, else on loops and try.

WARNING: an .ANT file runs without confirmation and can access the whole computer.
Only add programs you trust.

DESKTOP AND EXPLORER
The desktop shows only the contents of the C:\Desktop folder.
Drag icons, files and folders between the desktop, explorer windows and folders.
Dragging MOVES the object. Right click: open, open as folder, delete, new folder.

USB DRIVES
A removable drive plugged into the computer appears in My Computer with its real
size and free space. Nothing is copied automatically: SynteraOS works with the
files on the drive itself. Dragging between drives copies. Deleting on a USB
drive is permanent.

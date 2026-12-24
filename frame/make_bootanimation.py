"""Make a boot message for the frame.
Usage: python make_bootanimation.py "Loading your" "family photos..." [--font path/to/bold.ttf]
Needs Pillow. Writes bootanimation.zip and a preview, bootanimation.png, in the current folder.
"""
import argparse, io, zipfile
from PIL import Image, ImageDraw, ImageFont

SIZE = (1280, 800)
a = argparse.ArgumentParser()
a.add_argument("lines", nargs="+")
a.add_argument("--font", default="segoeuib.ttf")  # Segoe UI Bold on Windows; try DejaVuSans-Bold.ttf on Linux
a.add_argument("--height", type=int, default=132)
o = a.parse_args()

im = Image.new("RGB", SIZE, "black")
d = ImageDraw.Draw(im)
size = o.height
while True:  # shrink until the widest line fits
    font = ImageFont.truetype(o.font, size)
    if max(d.textlength(t, font=font) for t in o.lines) <= SIZE[0] * 0.92: break
    size -= 4
step = size * 1.25
for i, t in enumerate(o.lines):
    d.text((SIZE[0] / 2, SIZE[1] / 2 + (i - (len(o.lines) - 1) / 2) * step), t, font=font, fill="white", anchor="mm")
im.save("bootanimation.png")

b = io.BytesIO(); im.save(b, "PNG")
with zipfile.ZipFile("bootanimation.zip", "w", zipfile.ZIP_STORED) as z:  # Android needs it uncompressed
    z.writestr("desc.txt", f"{SIZE[0]} {SIZE[1]} 1\np 0 0 part0\n")
    z.writestr("part0/01.png", b.getvalue())
print("wrote bootanimation.zip and bootanimation.png")

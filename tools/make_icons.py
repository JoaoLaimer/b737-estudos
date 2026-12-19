"""Generate the app icons (amber tile with '737')."""
import sys
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]
def font(sz):
    for f in ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]:
        try: return ImageFont.truetype(f, sz)
        except OSError: pass
    return ImageFont.load_default()
for size, name, pad in [(512, "icon-512.png", 0), (192, "icon-192.png", 0), (180, "apple-touch-icon.png", 0)]:
    img = Image.new("RGB", (size, size), "#0e151d")
    d = ImageDraw.Draw(img)
    m = int(size * .12)
    d.rounded_rectangle([m, m, size - m, size - m], radius=int(size * .16), fill="#f5b400")
    f = font(int(size * .30))
    d.text((size / 2, size * .47), "737", font=f, fill="#111111", anchor="mm")
    f2 = font(int(size * .085))
    d.text((size / 2, size * .70), "ESTUDOS", font=f2, fill="#111111", anchor="mm")
    img.save(f"{out}/{name}")
print("ok")

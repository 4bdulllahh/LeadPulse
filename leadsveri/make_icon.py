"""One-off script: generates assets/icon.ico for the app (window icon + exe icon)."""

from PIL import Image, ImageDraw

SIZE = 256
BG = (66, 133, 244, 255)      # Google blue
CHECK = (255, 255, 255, 255)  # white


def rounded_square(size, radius, fill):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=fill)
    return img


def draw_check(img):
    draw = ImageDraw.Draw(img)
    w = img.width
    pts = [
        (w * 0.24, w * 0.53),
        (w * 0.43, w * 0.72),
        (w * 0.78, w * 0.30),
    ]
    draw.line(pts, fill=CHECK, width=int(w * 0.09), joint="curve")
    r = int(w * 0.045)
    for p in (pts[0], pts[-1]):
        draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=CHECK)
    return img


base = rounded_square(SIZE, radius=56, fill=BG)
base = draw_check(base)

base.save("assets/icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
base.save("assets/icon.png")
print("wrote assets/icon.ico and assets/icon.png")

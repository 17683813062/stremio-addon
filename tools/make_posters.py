"""
生成静态插件用的海报 PNG（纯标准库实现，无需 Pillow）。
海报比例 1:0.675（IMDb poster type），规格 300x400，小于 100KB。
每张海报用不同的主色调 + 竖向渐变 + 底部色带，便于在 Stremio 列表中区分。
"""
import struct
import zlib
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)


def write_png(path, width, height, pixel_fn):
    """pixel_fn(x, y) -> (r, g, b)"""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type 0 (None)
        for x in range(width):
            r, g, b = pixel_fn(x, y)
            raw += bytes((r, g, b))

    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)
    return len(png)


def make_poster(name, top_rgb, bottom_rgb, accent_rgb):
    """竖向渐变 + 顶部圆形色块 + 底部色带，构成一张可辨识的极简海报。"""
    w, h = 300, 400
    cx, cy, r = w // 2, int(h * 0.42), int(w * 0.30)

    def pixel(x, y):
        t = y / (h - 1)
        base = tuple(
            int(top_rgb[i] + (bottom_rgb[i] - top_rgb[i]) * t) for i in range(3)
        )
        # 顶部圆形色块
        if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
            return accent_rgb
        # 底部色带，模拟标题栏
        if y > int(h * 0.82):
            return tuple(max(0, c - 45) for c in base)
        return base

    size = write_png(ASSETS / name, w, h, pixel)
    return size


POSTERS = [
    ("poster-bbb.png", (24, 42, 78), (12, 20, 40), (245, 178, 66)),
    ("poster-sintel.png", (86, 26, 44), (34, 10, 18), (226, 92, 84)),
    ("poster-tears.png", (18, 62, 58), (8, 26, 24), (108, 196, 176)),
    ("poster-jellyfish.png", (34, 30, 84), (14, 12, 38), (140, 132, 240)),
    ("poster-series.png", (72, 46, 18), (30, 18, 6), (232, 176, 84)),
    ("poster-subtitle-demo.png", (30, 30, 34), (14, 14, 16), (188, 188, 196)),
]

if __name__ == "__main__":
    for name, top, bottom, accent in POSTERS:
        size = make_poster(name, top, bottom, accent)
        print(f"{name:28s} {size / 1024:6.1f} KB")

"""Mini-Maler: erzeugt abstrakte PNG-Bilder (nur stdlib: zlib+struct) — Hobby `malen`.

Jedes Bild ist deterministisch aus Motiv + Seed. Paletten folgen Stichwörtern im Motiv
(Katze → warm, Wald → grün, Nacht → dunkelblau …), sonst Zufall.
"""
import hashlib
import random
import struct
import zlib

W, H = 240, 180


def _write_png(path, rows):
    """rows: Liste von bytes-Zeilen (RGB, Länge = W*3)."""
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


PALETTES = {
    "katze": [(245, 150, 40), (60, 40, 30), (250, 235, 210), (200, 90, 30)],
    "tier": [(245, 150, 40), (60, 40, 30), (250, 235, 210), (200, 90, 30)],
    "feuer": [(230, 70, 30), (250, 200, 60), (60, 30, 20), (255, 130, 40)],
    "sonne": [(250, 200, 60), (240, 120, 40), (120, 60, 20), (255, 240, 190)],
    "wald": [(40, 110, 60), (20, 70, 40), (150, 190, 90), (90, 60, 30)],
    "baum": [(40, 110, 60), (20, 70, 40), (150, 190, 90), (90, 60, 30)],
    "wiese": [(90, 160, 70), (40, 100, 60), (220, 230, 130), (250, 230, 90)],
    "nacht": [(15, 20, 60), (30, 40, 110), (240, 240, 220), (120, 140, 220)],
    "himmel": [(70, 130, 220), (200, 225, 250), (250, 250, 255), (240, 200, 120)],
    "wasser": [(30, 90, 160), (80, 150, 200), (230, 245, 250), (40, 60, 90)],
    "feuerstelle": [(230, 70, 30), (250, 200, 60), (60, 30, 20), (255, 130, 40)],
    "huette": [(140, 90, 50), (90, 55, 30), (230, 190, 120), (200, 60, 40)],
}
FALLBACK = [
    [(70, 80, 160), (230, 120, 90), (250, 230, 150), (40, 40, 70)],
    [(30, 120, 110), (240, 180, 70), (250, 245, 220), (60, 40, 60)],
    [(150, 60, 120), (250, 200, 160), (60, 140, 160), (30, 30, 50)],
]


def _palette(motiv, rnd):
    low = (motiv or "").lower()
    for key, pal in PALETTES.items():
        if key in low:
            return pal
    return FALLBACK[rnd.randrange(len(FALLBACK))]


def paint(out_path, motiv="etwas", seed=0, mood=0.5):
    """Malt ein Bild und schreibt es als PNG. Rückgabe: out_path."""
    h = hashlib.sha256(f"{motiv}|{seed}".encode("utf-8")).digest()
    rnd = random.Random(int.from_bytes(h[:8], "big"))
    pal = _palette(motiv, rnd)
    c0, c1, c2, c3 = pal

    # Hintergrund: vertikaler Verlauf c0 → c1
    rows = []
    for y in range(H):
        t = y / (H - 1)
        col = bytes(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
        rows.append(bytearray(col * W))
    buf = [r for r in rows]

    def px(x, y, rgb):
        if 0 <= x < W and 0 <= y < H:
            i = x * 3
            buf[y][i:i + 3] = bytes(rgb)

    def circle(cx, cy, r, rgb):
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            for x in range(max(0, cx - r), min(W, cx + r + 1)):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    px(x, y, rgb)

    def rect(x0, y0, x1, y1, rgb):
        for y in range(max(0, y0), min(H, y1)):
            for x in range(max(0, x0), min(W, x1)):
                px(x, y, rgb)

    # Horizont + Bodenband
    horizon = int(H * (0.55 + 0.2 * rnd.random()))
    rect(0, horizon, W, H, c2)
    # Sonne / Mond
    circle(rnd.randint(30, W - 30), rnd.randint(20, max(24, horizon - 20)), rnd.randint(10, 22), c3)
    # Formen
    for _ in range(rnd.randint(5, 9)):
        kind = rnd.choice(("circle", "rect", "circle", "tri"))
        if kind == "circle":
            circle(rnd.randint(15, W - 15), rnd.randint(horizon - 30, H - 15), rnd.randint(8, 34), pal[rnd.randrange(4)])
        elif kind == "rect":
            x0 = rnd.randint(10, W - 50)
            y0 = rnd.randint(horizon - 40, H - 30)
            rect(x0, y0, x0 + rnd.randint(18, 55), y0 + rnd.randint(12, 40), pal[rnd.randrange(4)])
        else:
            cx, base = rnd.randint(30, W - 30), rnd.randint(horizon - 20, H - 10)
            hgt, wid = rnd.randint(20, 60), rnd.randint(15, 40)
            for y in range(hgt):
                w2 = int(wid * (1 - y / hgt) / 2) + 1
                rect(cx - w2, base - y, cx + w2, base - y + 1, pal[rnd.randrange(4)])
    # Rahmen
    for x in range(W):
        px(x, 0, c3); px(x, H - 1, c3)
    for y in range(H):
        px(0, y, c3); px(W - 1, y, c3)
    _write_png(out_path, [bytes(r) for r in buf])
    return out_path

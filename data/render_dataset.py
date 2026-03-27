"""
Font Dataset Renderer  v1.1
---------------------------
TTF okur : ./dataset/<Family>/
PNG yazar: ./rendered/<Family>/

Augmentations: perspektif + gaussian blur + JPEG artifact
Renk modu   : siyah-beyaz (1-bit)

Kurulum:
    pip install Pillow numpy

Çalıştır:
    python render_dataset.py
"""

import os
import io
import sys
import random
import string
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ── Ayarlar ───────────────────────────────────────────────────────────────────
DATASET_DIR  = "./font"    # TTF'lerin okunduğu klasör
RENDER_DIR   = "./dataset"   # PNG'lerin yazıldığı klasör
IMG_W        = 256
IMG_H        = 64
FONT_SIZE    = 36
N_PER_FONT   = 50
TEXT_LEN_MIN = 6
TEXT_LEN_MAX = 12

PERSP_LEVELS = [0.0, 0.0, 0.05, 0.08, -0.05, -0.08]  # 0.0 iki kez → düz çıkma ihtimali yüksek
BLUR_LEVELS  = [0.0, 0.0, 0.3, 0.5]                   # çoğunlukla keskin
JPEG_LEVELS  = [100, 100, 95, 85]                      # çoğunlukla artifact yok


CHARSET = string.ascii_letters + string.digits + " .,!?"

# ── Terminal renkleri ─────────────────────────────────────────────────────────
def c(text, color):
    codes = {"red":31, "green":32, "yellow":33, "cyan":36, "bold":1, "dim":2}
    return f"\033[{codes[color]}m{text}\033[0m"

def ask(prompt, default=None):
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{c('▶','cyan')} {prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print(); sys.exit(0)
    return val if val else default

# ── Yardımcılar ───────────────────────────────────────────────────────────────
def random_text():
    n = random.randint(TEXT_LEN_MIN, TEXT_LEN_MAX)
    return "".join(random.choices(CHARSET, k=n))

# ── Perspektif transform ──────────────────────────────────────────────────────
def _find_coeffs(src, dst):
    matrix = []
    for s, d in zip(src, dst):
        matrix.append([d[0], d[1], 1, 0, 0, 0, -s[0]*d[0], -s[0]*d[1]])
        matrix.append([0, 0, 0, d[0], d[1], 1, -s[1]*d[0], -s[1]*d[1]])
    A = np.array(matrix, dtype=float)
    b = np.array(src, dtype=float).reshape(8)
    return np.linalg.solve(A, b).tolist()

def apply_perspective(img: Image.Image, strength: float) -> Image.Image:
    if strength == 0.0:
        return img
    w, h   = img.size
    offset = int(abs(strength) * h)
    if strength > 0:
        src = [(0, 0),       (w, 0), (w, h), (0, h)       ]
        dst = [(0, -offset), (w, 0), (w, h), (0, h+offset)]
    else:
        src = [(0, 0), (w, 0),       (w, h),        (0, h)]
        dst = [(0, 0), (w, -offset), (w, h+offset), (0, h)]
    return img.transform(
        (w, h), Image.PERSPECTIVE, _find_coeffs(src, dst),
        resample=Image.BICUBIC, fillcolor=255
    )

# ── JPEG artifact ─────────────────────────────────────────────────────────────
def apply_jpeg(img: Image.Image, quality: int) -> Image.Image:
    if quality >= 100:
        return img
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).copy().convert("L")

# ── Tek görsel üret ───────────────────────────────────────────────────────────
def render_one(font_path: str, persp: float, blur: float, jpeg_q: int) -> Image.Image:
    text = random_text()
    img  = Image.new("L", (IMG_W, IMG_H), color=255)
    draw = ImageDraw.Draw(img)

    try:
        pil_font = ImageFont.truetype(font_path, FONT_SIZE)
    except Exception:
        pil_font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=pil_font)
    x    = max(0, (IMG_W - (bbox[2] - bbox[0])) // 2)
    y    = max(0, (IMG_H - (bbox[3] - bbox[1])) // 2)
    draw.text((x, y), text, fill=0, font=pil_font)

    img = apply_perspective(img, persp)
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur))
    img = apply_jpeg(img, jpeg_q)

    return img.convert("1")

# ── Bir family klasörünü render et ───────────────────────────────────────────
def render_family(family_name: str, n: int) -> int:
    src_dir = os.path.join(DATASET_DIR, family_name)
    out_dir = os.path.join(RENDER_DIR, family_name)

    ttf_files = [
        os.path.join(src_dir, f)
        for f in os.listdir(src_dir)
        if f.lower().endswith(".ttf")
    ]
    if not ttf_files:
        return 0

    os.makedirs(out_dir, exist_ok=True)

    rendered = 0
    for i in range(n):
        font_path = random.choice(ttf_files)
        persp     = random.choice(PERSP_LEVELS)
        blur      = random.choice(BLUR_LEVELS)
        jpeg_q    = random.choice(JPEG_LEVELS)

        try:
            img = render_one(font_path, persp, blur, jpeg_q)
        except Exception as e:
            print(c(f"\n    ⚠ ({os.path.basename(font_path)}): {e}", "red"))
            continue

        fname = f"{i:04d}_p{persp:+.2f}_b{blur:.1f}_j{jpeg_q}.png"
        img.save(os.path.join(out_dir, fname))
        rendered += 1

    return rendered

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print(c("\n╔════════════════════════════════════╗", "cyan"))
    print(c("║   Font Dataset Renderer  v1.1      ║", "cyan"))
    print(c("╚════════════════════════════════════╝", "cyan"))
    print(f"  Kaynak  : {c(DATASET_DIR, 'yellow')}")
    print(f"  Çıktı   : {c(RENDER_DIR, 'yellow')}")
    print(f"  Boyut   : {c(f'{IMG_W}x{IMG_H}', 'yellow')}")

    if not os.path.isdir(DATASET_DIR):
        print(c(f"\n❌ '{DATASET_DIR}' bulunamadı. "
                f"Önce font_dataset_builder.py çalıştır.", "red"))
        sys.exit(1)

    families = sorted([
        d for d in os.listdir(DATASET_DIR)
        if os.path.isdir(os.path.join(DATASET_DIR, d))
    ])

    if not families:
        print(c("\n❌ Dataset boş.", "red"))
        sys.exit(1)

    print(f"\n  {c(str(len(families)), 'bold')} class bulundu.")

    raw = ask("Font başına kaç görsel?", default=str(N_PER_FONT))
    try:
        n = max(1, int(raw))
    except ValueError:
        n = N_PER_FONT

    print()
    total = 0
    for idx, family in enumerate(families, 1):
        print(f"  [{idx}/{len(families)}] {c(family, 'bold')} ...",
              end=" ", flush=True)
        count = render_family(family, n)
        total += count
        print(c(f"✓  {count} görsel", "green"))

    print(f"\n{c('─'*44, 'cyan')}")
    print(f"  {c('Tamamlandı!', 'bold')}  "
          f"{c(str(total), 'cyan')} görsel  │  "
          f"{c(str(len(families)), 'cyan')} class")
    print(f"  Konum: {c(RENDER_DIR, 'yellow')}")


if __name__ == "__main__":
    main()
"""
Font Dataset Builder  v2.0
--------------------------
3 mod:
  1. Manuel   → tek tek font adı gir
  2. Random N → repo'dan rastgele N family indir
  3. Tümü     → Google Fonts'taki her şeyi indir (~1500+ family)


"""

import os
import re
import sys
import random
import shutil
import requests
from fontTools.ttLib import TTFont

# ── Sabitler ─────────────────────────────────────────────────────────────────
GITHUB_API  = "https://api.github.com/repos/google/fonts/git/trees/main?recursive=1"
RAW_BASE    = "https://raw.githubusercontent.com/google/fonts/main/"
TMP_DIR     = "./tmp_fonts"
DATASET_DIR = "./font"

# ── Terminal renkleri ─────────────────────────────────────────────────────────
def c(text, color):
    codes = {"red":31,"green":32,"yellow":33,"cyan":36,"bold":1,"dim":2}
    return f"\033[{codes[color]}m{text}\033[0m"

def header(text):
    print(f"\n{c('─'*52,'cyan')}\n{c(text,'bold')}\n{c('─'*52,'cyan')}")

def ask(prompt, default=None):
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{c('▶','cyan')} {prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print(); sys.exit(0)
    return val if val else default

def confirm(prompt, default="e"):
    ans = ask(f"{prompt} (e/h)", default=default)
    return (ans or "").lower() in ("e","evet","y","yes","")

def choose(prompt, options):
    print(f"\n{c(prompt,'bold')}")
    for i, opt in enumerate(options, 1):
        print(f"  {c(str(i),'cyan')}) {opt}")
    while True:
        raw = ask("Seçim")
        if raw and raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1
        print(c("  Geçersiz seçim.", "red"))

# ── GitHub tree ───────────────────────────────────────────────────────────────
_tree_cache = None

def fetch_tree():
    global _tree_cache
    if _tree_cache is not None:
        return _tree_cache
    print(f"\n{c('📡 Google Fonts repo tree çekiliyor...','yellow')}", end=" ", flush=True)
    r = requests.get(GITHUB_API, timeout=30)
    r.raise_for_status()
    _tree_cache = r.json().get("tree", [])
    print(c("✓", "green"))
    return _tree_cache

def all_font_families(tree):
    """Repo'daki tüm unique font family klasörlerini döner: {folder_name: folder_path}"""
    pattern = re.compile(r"^((?:ofl|apache|ufl)/([^/]+))/.*\.ttf$", re.IGNORECASE)
    families = {}
    for item in tree:
        m = pattern.match(item["path"])
        if m:
            families[m.group(2)] = m.group(1)
    return families

def find_ttf_paths(tree, folder_path):
    prefix = folder_path + "/"
    return [
        item["path"] for item in tree
        if item["path"].startswith(prefix) and item["path"].endswith(".ttf")
    ]

def find_by_name(tree, font_name):
    folder  = font_name.replace(" ", "").lower()
    pattern = re.compile(
        rf"^(?:ofl|apache|ufl)/{re.escape(folder)}/.*\.ttf$", re.IGNORECASE
    )
    return [item["path"] for item in tree if pattern.match(item["path"])]

# ── İndir ─────────────────────────────────────────────────────────────────────
def download_files(paths, tmp_dir, show_progress=True):
    os.makedirs(tmp_dir, exist_ok=True)
    downloaded = []
    for path in paths:
        filename = os.path.basename(path)
        dest     = os.path.join(tmp_dir, filename)
        if os.path.exists(dest):
            downloaded.append(dest)
            continue
        if show_progress:
            print(f"  {c('⬇','cyan')}  {filename} ...", end=" ", flush=True)
        r = requests.get(RAW_BASE + path, timeout=30)
        r.raise_for_status()
        with open(dest, "wb") as f:
            f.write(r.content)
        if show_progress:
            print(c(f"✓ ({len(r.content)/1024:.1f} KB)", "green"))
        downloaded.append(dest)
    return downloaded

# ── Parse ─────────────────────────────────────────────────────────────────────
def get_font_family(font_path):
    try:
        font = TTFont(font_path, lazy=True)
        for record in font["name"].names:
            if record.nameID == 1:
                name = record.toStr().strip()
                font.close()
                return name
        font.close()
    except Exception:
        pass
    # fallback: dosya adından çıkar
    base = os.path.splitext(os.path.basename(font_path))[0]
    for style in ["BoldItalic","Bold","Italic","Regular","Light",
                  "Medium","SemiBold","ExtraBold","Black","Thin"]:
        base = base.replace(style, "")
    return base.strip("-_ ")

# ── Organize ──────────────────────────────────────────────────────────────────
def organize(font_paths, dataset_dir, show_detail=True):
    result = {}
    for src in font_paths:
        family  = get_font_family(src)
        out_dir = os.path.join(dataset_dir, family)
        os.makedirs(out_dir, exist_ok=True)
        dest = os.path.join(out_dir, os.path.basename(src))
        shutil.move(src, dest)
        result.setdefault(family, []).append(os.path.basename(src))
        if show_detail:
            print(f"  {c('→','green')} {os.path.basename(src):40s} "
                  f"{c(f'[{family}]','yellow')}")
    return result

# ── Özet ──────────────────────────────────────────────────────────────────────
def print_summary(all_results):
    header("📊 Özet")
    total = 0
    for family, files in sorted(all_results.items()):
        print(f"  {c(family,'bold')}  {c(f'({len(files)} dosya)','dim')}")
        total += len(files)
    print(f"\n  {c('Toplam:','bold')} {total} TTF  │  "
          f"{c(str(len(all_results)),'bold')} class  │  "
          f"Konum: {c(DATASET_DIR,'cyan')}")

# ── Mod 1: Manuel ─────────────────────────────────────────────────────────────
def mode_manual(tree):
    all_results = {}
    while True:
        header("🔤 Manuel Font Ekle")
        font_name = ask("Font adı (Google Fonts'taki gibi)")
        if not font_name:
            print(c("  Boş olamaz.", "red")); continue

        paths = find_by_name(tree, font_name)
        if not paths:
            print(c(f"\n  ❌ '{font_name}' bulunamadı.", "red"))
            if confirm("  Tekrar dene?"):
                continue
            break

        print(f"\n  {c(str(len(paths)),'bold')} dosya bulundu:")
        for p in paths:
            print(f"    {c('·','cyan')} {os.path.basename(p)}")

        if confirm("\n  İndir ve ekle?"):
            tmp = os.path.join(TMP_DIR, font_name.replace(" ","_"))
            downloaded = download_files(paths, tmp)
            result = organize(downloaded, DATASET_DIR)
            for fam, files in result.items():
                all_results.setdefault(fam, []).extend(files)

        if not confirm("\nBaşka font ekle?"):
            break
    return all_results

# ── Mod 2: Random N ───────────────────────────────────────────────────────────
def mode_random(tree):
    families = all_font_families(tree)
    total    = len(families)
    print(f"\n  Repo'da toplam {c(str(total),'bold')} font family var.")

    raw = ask("Kaç family indirelim?", default="50")
    try:
        n = max(1, min(int(raw), total))
    except ValueError:
        n = 50

    selected = random.sample(list(families.items()), n)
    print(f"\n  {c(str(n),'bold')} family seçildi. Örnek:")
    for folder_name, _ in selected[:8]:
        print(f"    {c('·','cyan')} {folder_name}")
    if n > 8:
        print(f"    {c(f'... ve {n-8} tane daha','dim')}")

    if not confirm("\n  Başlayalım mı?"):
        return {}

    all_results = {}
    for idx, (folder_name, folder_path) in enumerate(selected, 1):
        paths = find_ttf_paths(tree, folder_path)
        if not paths:
            continue
        print(f"\n  [{idx}/{n}] {c(folder_name,'bold')} ({len(paths)} TTF)")
        tmp = os.path.join(TMP_DIR, folder_name)
        try:
            downloaded = download_files(paths, tmp, show_progress=True)
            result     = organize(downloaded, DATASET_DIR, show_detail=False)
            for fam, files in result.items():
                all_results.setdefault(fam, []).extend(files)
        except requests.HTTPError as e:
            print(c(f"    ⚠ HTTP hatası: {e}", "red"))
        except requests.ConnectionError:
            print(c("    ⚠ Bağlantı kesildi, atlanıyor.", "red"))

    return all_results

# ── Mod 3: Tümü ───────────────────────────────────────────────────────────────
def mode_all(tree):
    families = all_font_families(tree)
    total    = len(families)
    print(f"\n  {c(str(total),'bold')} font family bulundu.")
    print(c("  ⚠  Bu işlem uzun sürer ve birkaç GB disk alanı kullanır.", "yellow"))

    if not confirm("  Tümünü indir?", default="h"):
        return {}

    all_results = {}
    items = list(families.items())
    for idx, (folder_name, folder_path) in enumerate(items, 1):
        paths = find_ttf_paths(tree, folder_path)
        if not paths:
            continue
        print(f"  [{idx}/{total}] {c(folder_name,'bold')} ({len(paths)} TTF) ...",
              end=" ", flush=True)
        tmp = os.path.join(TMP_DIR, folder_name)
        try:
            downloaded = download_files(paths, tmp, show_progress=False)
            result     = organize(downloaded, DATASET_DIR, show_detail=False)
            for fam, files in result.items():
                all_results.setdefault(fam, []).extend(files)
            print(c("✓", "green"))
        except Exception as e:
            print(c(f"✗ ({e})", "red"))

    return all_results

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print(c("\n╔════════════════════════════════════╗", "cyan"))
    print(c("║   Font Dataset Builder  v2.0       ║", "cyan"))
    print(c("╚════════════════════════════════════╝", "cyan"))
    print(f"  Dataset : {c(DATASET_DIR,'yellow')}")

    try:
        tree = fetch_tree()
    except (requests.HTTPError, requests.ConnectionError) as e:
        print(c(f"\n❌ GitHub'a bağlanılamadı: {e}", "red"))
        sys.exit(1)

    families = all_font_families(tree)

    idx = choose(
        "İndirme modu seç:",
        [
            "Manuel       – tek tek font adı gir",
            f"Random N     – rastgele N family  (toplam {len(families)} var)",
            f"Tümü         – hepsini indir  (~{len(families)} family, birkaç GB)",
        ],
    )

    if idx == 0:
        results = mode_manual(tree)
    elif idx == 1:
        results = mode_random(tree)
    else:
        results = mode_all(tree)

    # Geçici klasörü temizle
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR, ignore_errors=True)

    if results:
        print_summary(results)
    else:
        print(c("\n  Hiç font eklenmedi.", "yellow"))


if __name__ == "__main__":
    main()
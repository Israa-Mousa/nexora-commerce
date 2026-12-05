"""
Pre-build Bagisto's product thumbnails as static files, so the browser gets them straight
from the web server instead of through the PHP /cache route (one PHP request per image).

Writes public/cache/{small,medium,large,original}/products/<id>/<file> for every image in
storage/app/public/products, using the same sizes as Webkul\\Shop\\CacheFilters
(small 100x100, medium 350x360, large 560x610, "cover" = fill + centre crop).
Re-run it after product images change:  python3 tools/nexora-static-thumbs.py [first_id-last_id]
(optional id range, e.g. 145-200, limits it to those product folders)
"""
import glob
import os
import shutil
import sys

from PIL import Image, ImageOps

SIZES = {"small": (100, 100), "medium": (350, 360), "large": (560, 610)}
lo, hi = (int(v) for v in sys.argv[1].split("-")) if len(sys.argv) > 1 else (0, 10**9)
n = 0
for src in sorted(glob.glob("storage/app/public/products/*/*")):
    if not lo <= int(src.split("/")[-2]) <= hi:
        continue
    rel = os.path.relpath(src, "storage/app/public")  # products/<id>/<file>
    if not rel.lower().endswith((".webp", ".jpg", ".jpeg", ".png")):
        continue
    im = Image.open(src)
    fmt = (im.format or "WEBP").upper()
    for name, size in SIZES.items():
        dst = os.path.join("public/cache", name, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        out = ImageOps.fit(im.convert("RGB"), size, Image.LANCZOS, centering=(0.5, 0.5))
        if fmt == "WEBP":
            out.save(dst, "WEBP", quality=86, method=6)
        elif fmt in ("JPEG", "JPG"):
            out.save(dst, "JPEG", quality=88, optimize=True)
        else:
            out.save(dst, fmt)
    dst = os.path.join("public/cache/original", rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    n += 1
print(n, "images ->", sum(len(f) for _, _, f in os.walk("public/cache")), "static files")

"""Universal brand asset manager for Atelier Workshop Studio (Mongel edition).

Handles virtually all raster & vector formats (.svg, .pdf, .ai, .png, .jpg,
.jpeg, .webp, .bmp, .gif, .tif, .tiff, .ico, .jfif, .tga, .avif, .heic, etc.),
normalizes them into clean high-res agent-ready PNGs under `assets/ready/`,
extracts dominant hex palettes, and composites crisp logos onto posters/visuals.
"""

from __future__ import annotations

import io
import re
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageOps

from app.database import (
    ASSETS_ORIGINALS_DIR,
    ASSETS_READY_DIR,
    IMAGES_DIR,
    ensure_dirs,
)

SUPPORTED_EXTENSIONS = {
    # Vectors / documents
    ".svg",
    ".pdf",
    ".ai",
    ".eps",
    # Rasters
    ".png",
    ".jpg",
    ".jpeg",
    ".jfif",
    ".webp",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
    ".ico",
    ".tga",
    ".ppm",
    ".avif",
    ".heic",
    ".heif",
}


def _safe_stem(filename: str) -> str:
    stem = Path(filename).stem
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    cleaned = stem.translate(tr_map).lower()
    cleaned = re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")
    return cleaned[:40] or "asset"


def _extract_palette(img: Image.Image, max_colors: int = 4) -> list[str]:
    """Extract top dominant hex colors ignoring transparent pixels."""
    thumb = img.convert("RGBA").copy()
    thumb.thumbnail((120, 120))
    pixels = [
        (r, g, b)
        for r, g, b, a in thumb.getdata()
        if a > 120
    ]
    if not pixels:
        return []
    # Quantize slightly to group close shades
    quantized = [((r // 24) * 24, (g // 24) * 24, (b // 24) * 24) for r, g, b in pixels]
    counts = Counter(quantized)
    palette: list[str] = []
    for (r, g, b), _ in counts.most_common(12):
        hex_code = f"#{r:02X}{g:02X}{b:02X}"
        if hex_code not in palette:
            palette.append(hex_code)
        if len(palette) >= max_colors:
            break
    return palette


def _remove_near_white_bg(img: Image.Image, threshold: int = 242) -> Image.Image:
    """Optional light cleanup for logos uploaded on solid white backgrounds."""
    rgba = img.convert("RGBA")
    data = list(rgba.getdata())
    new_data = [
        (r, g, b, 0) if (r >= threshold and g >= threshold and b >= threshold and a > 0) else (r, g, b, a)
        for (r, g, b, a) in data
    ]
    rgba.putdata(new_data)
    return rgba


def _trim_transparent(img: Image.Image, pad: int = 16) -> Image.Image:
    rgba = img.convert("RGBA")
    bbox = rgba.getbbox()
    if not bbox:
        return rgba
    cropped = rgba.crop(bbox)
    out = Image.new("RGBA", (cropped.width + pad * 2, cropped.height + pad * 2), (0, 0, 0, 0))
    out.paste(cropped, (pad, pad), cropped)
    return out


def _render_vector_with_pymupdf(raw_bytes: bytes, ext: str, target_max_px: int = 1200) -> Image.Image:
    import pymupdf

    filetype = "pdf" if ext in (".pdf", ".ai") else ext.lstrip(".")
    doc = pymupdf.open(stream=raw_bytes, filetype=filetype)
    try:
        if doc.page_count < 1:
            raise ValueError("Vektör/PDF dosyasında sayfa bulunamadı.")
        page = doc[0]
        rect = page.rect
        max_side = max(rect.width, rect.height, 1.0)
        zoom = min(max(target_max_px / max_side, 1.0), 10.0)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
        return Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    finally:
        doc.close()


def convert_and_store_asset(
    *,
    filename: str,
    raw_bytes: bytes,
    category: str = "logo",
    remove_white_bg: bool = False,
) -> dict[str, Any]:
    """Save original file in `assets/originals/` and normalized PNG in `assets/ready/`."""
    ensure_dirs()
    ext = Path(filename).suffix.lower()
    if not ext:
        ext = ".png"

    uid = uuid.uuid4().hex[:10]
    stem = _safe_stem(filename)
    orig_filename = f"{stem}_{uid}{ext}"
    orig_path = ASSETS_ORIGINALS_DIR / orig_filename
    orig_path.write_bytes(raw_bytes)

    target_max = 1200 if category == "logo" else 1600
    img: Optional[Image.Image] = None
    last_error: Optional[Exception] = None

    # 1) Try PyMuPDF first for vector formats (.svg, .pdf, .ai)
    if ext in (".svg", ".pdf", ".ai"):
        try:
            img = _render_vector_with_pymupdf(raw_bytes, ext, target_max_px=target_max)
        except Exception as exc:
            last_error = exc

    # 2) Try Pillow for all raster formats (and EPS if supported)
    if img is None:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                if getattr(opened, "n_frames", 1) > 1:
                    opened.seek(0)
                opened = ImageOps.exif_transpose(opened)
                img = opened.convert("RGBA")
        except Exception as exc:
            last_error = exc

    # 3) Final fallback: try PyMuPDF auto-detect (works for some SVG/XPS/PDF variants)
    if img is None:
        try:
            img = _render_vector_with_pymupdf(raw_bytes, ".pdf", target_max_px=target_max)
        except Exception:
            pass

    if img is None:
        orig_path.unlink(missing_ok=True)
        raise ValueError(
            f"'{filename}' ({ext}) dönüştürülemedi: {last_error}. "
            "Lütfen SVG, PDF, AI, PNG, JPG, WEBP, GIF, BMP, TIFF veya ICO yükleyin."
        )

    if category == "logo":
        if remove_white_bg:
            img = _remove_near_white_bg(img)
        img = _trim_transparent(img, pad=18)
        img.thumbnail((target_max, target_max), Image.Resampling.LANCZOS)
    else:
        img.thumbnail((target_max, target_max), Image.Resampling.LANCZOS)
        # Flatten inspiration/photo onto clean white if no transparency needed
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg

    ready_filename = f"{category}_{stem}_{uid}.png"
    ready_path = ASSETS_READY_DIR / ready_filename
    img.save(ready_path, format="PNG", optimize=True)

    palette = _extract_palette(img)
    return {
        "original_filename": filename,
        "original_ext": ext,
        "original_path": str(orig_path),
        "ready_path": str(ready_path),
        "ready_url": f"/media/assets/{ready_filename}",
        "width": img.width,
        "height": img.height,
        "palette": palette,
    }


def apply_logo_overlay(
    *,
    base_media_url: str,
    logo_ready_path: str,
    position: str = "bottom-right",
    scale_pct: int = 20,
    opacity_pct: int = 95,
    prefix: str = "branded",
) -> str:
    """Composite a crisp transparent Mongel logo PNG onto a generated Feed/Story image."""
    ensure_dirs()
    if not base_media_url.startswith("/media/images/"):
        raise ValueError("Geçersiz görsel yolu.")
    base_name = base_media_url.replace("/media/images/", "", 1)
    base_path = (IMAGES_DIR / base_name).resolve()
    if base_path.parent != IMAGES_DIR.resolve() or not base_path.exists():
        raise FileNotFoundError("Hedef Instagram görseli bulunamadı.")

    logo_path = Path(logo_ready_path)
    if not logo_path.exists():
        raise FileNotFoundError("Logo dosyası bulunamadı.")

    with Image.open(base_path) as base_img, Image.open(logo_path) as logo_img:
        canvas = base_img.convert("RGBA")
        logo = logo_img.convert("RGBA")

        scale = max(8, min(42, int(scale_pct))) / 100.0
        target_w = max(48, int(canvas.width * scale))
        ratio = target_w / max(1, logo.width)
        target_h = max(48, int(logo.height * ratio))
        logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

        opacity = max(20, min(100, int(opacity_pct))) / 100.0
        if opacity < 1.0:
            r, g, b, a = logo.split()
            a = a.point(lambda px: int(px * opacity))
            logo = Image.merge("RGBA", (r, g, b, a))

        pad = max(24, int(min(canvas.width, canvas.height) * 0.045))
        if position == "top-left":
            x, y = pad, pad
        elif position == "top-right":
            x, y = canvas.width - logo.width - pad, pad
        elif position == "top-center":
            x, y = (canvas.width - logo.width) // 2, pad
        elif position == "bottom-left":
            x, y = pad, canvas.height - logo.height - pad
        elif position == "bottom-center":
            x, y = (canvas.width - logo.width) // 2, canvas.height - logo.height - pad
        else:  # bottom-right
            x, y = canvas.width - logo.width - pad, canvas.height - logo.height - pad

        canvas.alpha_composite(logo, dest=(max(0, x), max(0, y)))
        out_name = f"{prefix}_{uuid.uuid4().hex[:10]}.png"
        out_path = IMAGES_DIR / out_name
        canvas.convert("RGB").save(out_path, format="PNG", optimize=True)
        return f"/media/images/{out_name}"

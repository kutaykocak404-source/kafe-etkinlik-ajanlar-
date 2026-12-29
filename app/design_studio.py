"""Official MONGEL COFFEE Design Studio ("SAVORED WITH SOUL").

Uses the exact Mongel Coffee brand identity extracted from `mongel branding taslak.pdf`:
- Palette: #FCFCEF (Cream/Ivory), #20284C (Midnight Navy), #C9D9F1 (Angel Sky Blue), #3D1534 (Velvet Plum)
- Typography: Geometric Bold Sans (Gotham-style) + Ink Free handwritten accent (`Inkfree.ttf`)
- Logos: Main MONGEL COFFEE vector logo + theme-matched individual winged-monkey mascot PNGs
"""

from __future__ import annotations

import textwrap
import uuid
from pathlib import Path
from typing import Any, Optional

import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.database import IMAGES_DIR, ensure_dirs

# Official MONGEL COFFEE Brand Palette
MONGEL_CREAM = (252, 252, 239)   # #FCFCEF
MONGEL_NAVY = (32, 40, 76)       # #20284C
MONGEL_SKY = (201, 217, 241)     # #C9D9F1
MONGEL_PLUM = (61, 21, 52)       # #3D1534
MONGEL_MUTED = (88, 96, 128)     # Soft slate-navy for readable secondary copy
MONGEL_BORDER = (182, 198, 224)  # Crisp sky-navy border
WHITE = (255, 255, 255)


def _font(size: int, *, style: str = "sans", bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load Mongel brand fonts: `hand` (Ink Free) or `sans` (Gotham-like clean geometric bold/book)."""
    if style == "hand":
        candidates = [
            "C:/Windows/Fonts/Inkfree.ttf",
            "C:/Windows/Fonts/segoepr.ttf",
            "C:/Windows/Fonts/segoesc.ttf",
        ]
    elif bold:
        candidates = [
            "C:/Windows/Fonts/Gotham-Bold.ttf",
            "C:/Windows/Fonts/seguibl.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/bahnschrift.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
    else:
        candidates = [
            "C:/Windows/Fonts/Gotham-Book.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/bahnschrift.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def pick_best_logo_for_workshop(
    *,
    category: str,
    title: str,
    logos: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Match the most thematically appropriate Mongel mascot/logo using mood_tags, name, and notes."""
    active = [l for l in logos if l.get("is_active", True) and l.get("ready_path") and Path(l["ready_path"]).exists()]
    if not active:
        return None

    haystack = f"{category} {title}".lower()
    keyword_buckets = [
        (["seramik", "kil", "çamur", "camur", "kupa", "pottery", "clay"], ["seramik", "kil", "kupa"]),
        (["mum", "koku", "soya", "candle", "aromaterapi"], ["mum", "huzur", "meditasyon", "bulut"]),
        (["linol", "baskı", "baski", "resim", "tuval", "suluboya", "boya"], ["resim", "linol", "sanat", "buzlu"]),
        (["kolaj", "zine", "defter", "yazı"], ["kolaj", "zine", "keyif"]),
        (["kahve", "espresso", "matcha", "latte"], ["kahve", "matcha"]),
    ]

    desired_tokens: set[str] = set()
    for triggers, targets in keyword_buckets:
        if any(t in haystack for t in triggers):
            desired_tokens.update(targets)

    best_logo = active[0]
    best_score = -1
    for logo in active:
        tags_text = " ".join(logo.get("mood_tags") or []).lower()
        name_notes = f"{logo.get('name', '')} {logo.get('user_notes', '')}".lower()
        score = 0
        for tok in desired_tokens:
            if tok in tags_text:
                score += 5
            elif tok in name_notes:
                score += 3
        if "ana logo" in tags_text or "ana logo" in name_notes:
            score += 1
        if score > best_score:
            best_score = score
            best_logo = logo
    return best_logo


def _find_main_brand_logo(logos: list[dict[str, Any]], fallback: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    for logo in logos:
        if not logo.get("is_active", True):
            continue
        nm = (logo.get("name") or "").lower()
        tags = " ".join(logo.get("mood_tags") or []).lower()
        if "ana logo" in nm or ("ana logo" in tags and "coffee" in nm):
            if logo.get("ready_path") and Path(logo["ready_path"]).exists():
                return logo
    return fallback


def _recolor_dark_line_art(logo: Image.Image, color: tuple[int, int, int]) -> Image.Image:
    """Recolor dark monochrome Mongel line art cleanly into brand Navy (#20284C) or Cream (#FCFCEF)."""
    rgba = logo.convert("RGBA")
    r_c, g_c, b_c = color
    px = rgba.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 12:
                # Preserve white fills inside line art only if bright & opaque; tint dark strokes cleanly
                lum = (r + g + b) // 3
                if lum < 160:
                    px[x, y] = (r_c, g_c, b_c, a)
    return rgba


def _paste_logo(
    canvas: Image.Image,
    logo_path: Optional[str],
    box: tuple[int, int, int, int],
    *,
    tint: Optional[tuple[int, int, int]] = None,
) -> None:
    if not logo_path or not Path(logo_path).exists():
        return
    try:
        with Image.open(logo_path) as raw:
            logo = raw.convert("RGBA")
            x, y, max_w, max_h = box
            logo.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            if tint is not None:
                logo = _recolor_dark_line_art(logo, tint)
            dx = x + (max_w - logo.width) // 2
            dy = y + (max_h - logo.height) // 2
            canvas.alpha_composite(logo, dest=(dx, dy))
    except Exception:
        return


def _make_qr(url: str, size: int = 220) -> Image.Image:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color=MONGEL_NAVY, back_color=MONGEL_CREAM).convert("RGBA")
    return qr_img.resize((size, size), Image.Resampling.NEAREST)


def _resolve_booking_url(settings: dict[str, Any], override_url: Optional[str] = None) -> str:
    if override_url and override_url.strip():
        return override_url.strip()
    if settings.get("booking_url") and str(settings["booking_url"]).strip():
        return str(settings["booking_url"]).strip()
    handle = str(settings.get("instagram_handle") or "mongelcoffee").strip().lstrip("@")
    return f"https://instagram.com/{handle}"


def _resolve_image_path(media_url: Optional[str]) -> Optional[Path]:
    if not media_url or not media_url.startswith("/media/images/"):
        return None
    candidate = (IMAGES_DIR / media_url.replace("/media/images/", "", 1)).resolve()
    return candidate if candidate.exists() else None


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    *,
    x: int,
    y: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    width_chars: int,
    line_height: int,
    max_lines: int = 5,
) -> int:
    lines = textwrap.wrap(text or "", width=width_chars)[:max_lines]
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height
    return y


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    text: str,
    *,
    x: int,
    y: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    pad_x: int = 24,
    pad_y: int = 12,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    w = (bbox[2] - bbox[0]) + pad_x * 2
    h = (bbox[3] - bbox[1]) + pad_y * 2
    draw.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y - 2), text, font=font, fill=fg)
    return x + w


def _add_navy_plum_gradient(img: Image.Image, height_ratio: float = 0.64, max_alpha: int = 236) -> Image.Image:
    base = img.convert("RGBA")
    w, h = base.size
    grad_h = int(h * height_ratio)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = overlay.load()
    start_y = h - grad_h
    for row in range(start_y, h):
        t = (row - start_y) / max(1, grad_h)
        alpha = int((t ** 1.3) * max_alpha)
        # Smooth blend from Midnight Navy (#20284C) toward Velvet Plum (#3D1534) at bottom
        r = int(32 + (61 - 32) * t)
        g = int(40 + (21 - 40) * t)
        b = int(76 + (52 - 76) * t)
        for col in range(w):
            px[col, row] = (r, g, b, alpha)
    return Image.alpha_composite(base, overlay)


def generate_carousel_slides_png(
    *,
    pkg: dict[str, Any],
    settings: dict[str, Any],
    logo_asset: Optional[dict[str, Any]] = None,
    all_logos: Optional[list[dict[str, Any]]] = None,
) -> list[str]:
    """Generate 4 ready-to-upload 1080x1350 MONGEL COFFEE Instagram Carousel PNG slides."""
    ensure_dirs()
    ws = pkg["workshop"]
    ig = pkg["instagram"]
    slides = ig.get("carousel_slides") or []
    cafe_name = settings.get("cafe_name") or "Mongel Coffee"
    handle = settings.get("instagram_handle") or "@mongelcoffee"

    mascot_path = logo_asset["ready_path"] if logo_asset else None
    main_logo = _find_main_brand_logo(all_logos or [], logo_asset)
    main_logo_path = main_logo["ready_path"] if main_logo else mascot_path
    pkg_id = pkg["id"]

    w, h = 1080, 1350
    urls: list[str] = []

    f_h1 = _font(62, style="sans", bold=True)
    f_h2 = _font(48, style="sans", bold=True)
    f_hand_lg = _font(42, style="hand")
    f_hand_md = _font(34, style="hand")
    f_body = _font(29, style="sans")
    f_bold = _font(29, style="sans", bold=True)
    f_small = _font(23, style="sans", bold=True)

    # ---- SLIDE 1: Hero Cover (Photo + Midnight Navy/Plum Gradient + Main Mongel Logo) ----
    feed_path = _resolve_image_path(pkg.get("feed_image_url"))
    if feed_path:
        with Image.open(feed_path) as bg_src:
            slide1 = ImageOps.fit(bg_src.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
        slide1 = _add_navy_plum_gradient(slide1, height_ratio=0.66, max_alpha=240)
    else:
        slide1 = Image.new("RGBA", (w, h), MONGEL_NAVY + (255,))
    draw1 = ImageDraw.Draw(slide1)

    _draw_pill(draw1, f"{cafe_name.upper()}  •  {ws.get('category', '').upper()}", x=62, y=62, font=f_small, bg=MONGEL_NAVY, fg=MONGEL_CREAM)
    if main_logo_path:
        draw1.rounded_rectangle((w - 236, 48, w - 56, 228), radius=36, fill=MONGEL_CREAM + (242,))
        _paste_logo(slide1, main_logo_path, (w - 222, 62, 152, 152), tint=MONGEL_NAVY)

    s1_title = (slides[0].get("headline") if len(slides) > 0 else None) or ws.get("title", "")
    s1_sub = (slides[0].get("body_text") if len(slides) > 0 else None) or ws.get("subtitle", "")

    y = 820
    draw1.text((68, y - 54), "Savored with Soul", font=f_hand_md, fill=MONGEL_SKY)
    y = _draw_wrapped(draw1, s1_title, x=68, y=y, font=f_h1, fill=MONGEL_CREAM, width_chars=23, line_height=74, max_lines=3)
    y += 14
    y = _draw_wrapped(draw1, s1_sub, x=68, y=y, font=f_body, fill=MONGEL_SKY, width_chars=42, line_height=40, max_lines=2)

    draw1.rounded_rectangle((62, h - 154, w - 62, h - 54), radius=24, fill=MONGEL_CREAM + (244,))
    draw1.text((94, h - 122), f"{ws.get('suggested_day_time', '')}  •  {ws.get('suggested_price_try', '')} TL", font=f_bold, fill=MONGEL_NAVY)
    draw1.text((w - 240, h - 118), "Kaydır →  1/4", font=f_small, fill=MONGEL_PLUM)

    name1 = f"carousel_pkg{pkg_id}_s1_{uuid.uuid4().hex[:8]}.png"
    slide1.convert("RGB").save(IMAGES_DIR / name1, format="PNG", optimize=True)
    urls.append(f"/media/images/{name1}")

    # ---- SLIDE 2: Cream & Sky Blue Experience Card + Matched Mongel Mascot ----
    slide2 = Image.new("RGBA", (w, h), MONGEL_CREAM + (255,))
    draw2 = ImageDraw.Draw(slide2)
    draw2.rectangle((0, 0, w, 24), fill=MONGEL_NAVY)
    draw2.rectangle((34, 46, w - 34, h - 34), outline=MONGEL_SKY, width=4)

    _draw_pill(draw2, "02 / ATÖLYE DENEYİMİ", x=74, y=82, font=f_small, bg=MONGEL_PLUM, fg=MONGEL_CREAM)
    if mascot_path:
        draw2.ellipse((w - 260, 62, w - 64, 258), fill=MONGEL_SKY + (255,))
        _paste_logo(slide2, mascot_path, (w - 246, 76, 168, 168), tint=MONGEL_NAVY)

    s2_head = (slides[1].get("headline") if len(slides) > 1 else None) or "Neler Yapacağız?"
    s2_body = (slides[1].get("body_text") if len(slides) > 1 else None) or ws.get("why_now", "")

    y = 180
    y = _draw_wrapped(draw2, s2_head, x=74, y=y, font=f_h1, fill=MONGEL_NAVY, width_chars=18, line_height=72, max_lines=2)
    draw2.text((74, y + 6), "Ellerinle üret, kahveni yudumla", font=f_hand_md, fill=MONGEL_PLUM)
    y += 64
    y = _draw_wrapped(draw2, s2_body, x=74, y=y, font=f_body, fill=MONGEL_MUTED, width_chars=44, line_height=38, max_lines=3)

    y += 24
    highlights = ws.get("experience_highlights") or []
    for idx, item in enumerate(highlights[:3], start=1):
        draw2.rounded_rectangle((74, y, w - 74, y + 174), radius=26, fill=WHITE, outline=MONGEL_BORDER, width=2)
        badge_bg = MONGEL_NAVY if idx % 2 == 1 else MONGEL_PLUM
        draw2.ellipse((104, y + 54, 168, y + 118), fill=badge_bg)
        draw2.text((127, y + 68), str(idx), font=f_bold, fill=MONGEL_CREAM)
        _draw_wrapped(draw2, item, x=196, y=y + 34, font=f_body, fill=MONGEL_NAVY, width_chars=35, line_height=39, max_lines=3)
        y += 198

    draw2.text((74, h - 98), f"{cafe_name.upper()}  •  SAVORED WITH SOUL", font=f_small, fill=MONGEL_NAVY)
    draw2.text((w - 210, h - 98), "Kaydır →  2/4", font=f_small, fill=MONGEL_PLUM)

    name2 = f"carousel_pkg{pkg_id}_s2_{uuid.uuid4().hex[:8]}.png"
    slide2.convert("RGB").save(IMAGES_DIR / name2, format="PNG", optimize=True)
    urls.append(f"/media/images/{name2}")

    # ---- SLIDE 3: Angel Sky Blue + Midnight Navy All-Inclusive Card ----
    slide3 = Image.new("RGBA", (w, h), MONGEL_SKY + (255,))
    draw3 = ImageDraw.Draw(slide3)
    draw3.rounded_rectangle((42, 42, w - 42, h - 42), radius=34, fill=MONGEL_CREAM, outline=MONGEL_NAVY, width=3)

    _draw_pill(draw3, "03 / HER ŞEY DAHİL", x=84, y=86, font=f_small, bg=MONGEL_NAVY, fg=MONGEL_CREAM)
    _paste_logo(slide3, mascot_path, (w - 246, 72, 160, 160), tint=MONGEL_NAVY)

    s3_head = (slides[2].get("headline") if len(slides) > 2 else None) or "Fiyata Neler Dahil?"
    y = 186
    y = _draw_wrapped(draw3, s3_head, x=84, y=y, font=f_h1, fill=MONGEL_NAVY, width_chars=18, line_height=72, max_lines=2)

    # Velvet Plum Cafe Pairing Banner
    y += 28
    draw3.rounded_rectangle((84, y, w - 84, y + 216), radius=28, fill=MONGEL_PLUM)
    draw3.text((120, y + 28), "Mongel İkram Eşleşmesi", font=f_hand_md, fill=MONGEL_SKY)
    _draw_wrapped(draw3, ws.get("cafe_pairing", ""), x=120, y=y + 82, font=f_body, fill=MONGEL_CREAM, width_chars=38, line_height=40, max_lines=3)
    y += 252

    # Materials card
    draw3.rounded_rectangle((84, y, w - 84, h - 164), radius=28, fill=WHITE, outline=MONGEL_SKY, width=3)
    draw3.text((120, y + 32), "MASADA SENİ BEKLEYENLER", font=f_small, fill=MONGEL_NAVY)
    my = y + 82
    for mat in (ws.get("materials_list") or [])[:5]:
        my = _draw_wrapped(draw3, f"✦  {mat}", x=120, y=my, font=f_body, fill=MONGEL_NAVY, width_chars=38, line_height=38, max_lines=2)
        my += 10

    draw3.text((84, h - 104), f"Süre: {ws.get('duration_minutes', 120)} dk  •  Kontenjan: {ws.get('capacity_max', 12)} kişi", font=f_small, fill=MONGEL_NAVY)
    draw3.text((w - 220, h - 104), "Kaydır →  3/4", font=f_small, fill=MONGEL_PLUM)

    name3 = f"carousel_pkg{pkg_id}_s3_{uuid.uuid4().hex[:8]}.png"
    slide3.convert("RGB").save(IMAGES_DIR / name3, format="PNG", optimize=True)
    urls.append(f"/media/images/{name3}")

    # ---- SLIDE 4: Deep Velvet Plum (#3D1534) & Midnight Navy CTA Card ----
    slide4 = Image.new("RGBA", (w, h), MONGEL_PLUM + (255,))
    draw4 = ImageDraw.Draw(slide4)
    draw4.rounded_rectangle((46, 46, w - 46, h - 46), radius=36, outline=MONGEL_SKY, width=3)

    if main_logo_path:
        draw4.rounded_rectangle((w // 2 - 122, 86, w // 2 + 122, 330), radius=52, fill=MONGEL_CREAM)
        _paste_logo(slide4, main_logo_path, (w // 2 - 102, 106, 204, 204), tint=MONGEL_NAVY)
        y = 368
    else:
        y = 180

    _draw_pill(draw4, "SINIRLI KONTENJAN • KAYIT AÇIK", x=275, y=y, font=f_small, bg=MONGEL_SKY, fg=MONGEL_NAVY)
    y += 88
    y = _draw_wrapped(draw4, ws.get("title", ""), x=92, y=y, font=f_h2, fill=MONGEL_CREAM, width_chars=26, line_height=62, max_lines=3)
    draw4.text((92, y + 6), "Savored with Soul — Masada görüşelim!", font=f_hand_md, fill=MONGEL_SKY)

    y += 64
    draw4.rounded_rectangle((92, y, w - 92, y + 300), radius=28, fill=MONGEL_NAVY, outline=MONGEL_SKY, width=2)
    draw4.text((132, y + 32), "TARİH & SAAT", font=f_small, fill=MONGEL_SKY)
    draw4.text((132, y + 68), ws.get("suggested_day_time", ""), font=f_bold, fill=MONGEL_CREAM)

    draw4.text((132, y + 138), "KATILIM ÜCRETİ", font=f_small, fill=MONGEL_SKY)
    draw4.text((132, y + 174), f"{ws.get('suggested_price_try', '')} TL  (malzemeler + ikram dahil)", font=f_bold, fill=MONGEL_CREAM)

    if ws.get("duo_ticket_price_try"):
        draw4.text((132, y + 236), f"Arkadaşınla Gel (2 Kişi): {ws['duo_ticket_price_try']} TL", font=f_hand_md, fill=MONGEL_CREAM)

    draw4.rounded_rectangle((92, h - 208, w - 92, h - 102), radius=28, fill=MONGEL_CREAM)
    draw4.text((146, h - 174), f"Yerini ayırtmak için DM at  •  {handle}", font=f_bold, fill=MONGEL_NAVY)
    draw4.text((w - 150, h - 82), "4/4", font=f_small, fill=MONGEL_SKY)

    name4 = f"carousel_pkg{pkg_id}_s4_{uuid.uuid4().hex[:8]}.png"
    slide4.convert("RGB").save(IMAGES_DIR / name4, format="PNG", optimize=True)
    urls.append(f"/media/images/{name4}")

    return urls


def generate_cafe_qr_poster_png(
    *,
    pkg: dict[str, Any],
    settings: dict[str, Any],
    logo_asset: Optional[dict[str, Any]] = None,
    all_logos: Optional[list[dict[str, Any]]] = None,
    booking_url: Optional[str] = None,
) -> str:
    """Generate a print-ready A4 MONGEL COFFEE counter/window poster (1240x1754) with QR code."""
    ensure_dirs()
    ws = pkg["workshop"]
    cafe_name = settings.get("cafe_name") or "Mongel Coffee"
    handle = settings.get("instagram_handle") or "@mongelcoffee"
    city = settings.get("city_district") or ""
    qr_target = _resolve_booking_url(settings, booking_url)

    mascot_path = logo_asset["ready_path"] if logo_asset else None
    main_logo = _find_main_brand_logo(all_logos or [], logo_asset)
    main_logo_path = main_logo["ready_path"] if main_logo else mascot_path

    w, h = 1240, 1754
    poster = Image.new("RGBA", (w, h), MONGEL_CREAM + (255,))
    draw = ImageDraw.Draw(poster)

    # Top Navy Banner
    draw.rectangle((0, 0, w, 250), fill=MONGEL_NAVY)
    draw.rectangle((36, 36, w - 36, h - 36), outline=MONGEL_SKY, width=3)

    f_title = _font(60, style="sans", bold=True)
    f_hand = _font(40, style="hand")
    f_sub = _font(30, style="sans")
    f_bold = _font(31, style="sans", bold=True)
    f_small = _font(23, style="sans", bold=True)

    draw.text((88, 68), cafe_name.upper(), font=_font(48, style="sans", bold=True), fill=MONGEL_CREAM)
    draw.text((88, 132), "Savored with Soul  •  Workshop & Sanat Atölyesi", font=f_hand, fill=MONGEL_SKY)
    draw.text((88, 190), city, font=f_small, fill=MONGEL_CREAM)

    if main_logo_path:
        draw.rounded_rectangle((w - 256, 46, w - 76, 226), radius=34, fill=MONGEL_CREAM)
        _paste_logo(poster, main_logo_path, (w - 242, 60, 152, 152), tint=MONGEL_NAVY)

    # Hero workshop image framed with Sky Blue accent mat
    feed_path = _resolve_image_path(pkg.get("feed_image_url"))
    img_top, img_bottom = 290, 960
    draw.rounded_rectangle((78, img_top - 12, w - 78, img_bottom + 12), radius=24, fill=MONGEL_SKY)
    if feed_path:
        with Image.open(feed_path) as src:
            fitted = ImageOps.fit(src.convert("RGB"), (w - 180, img_bottom - img_top), Image.Resampling.LANCZOS)
        poster.paste(fitted, (90, img_top))
    else:
        draw.rectangle((90, img_top, w - 90, img_bottom), fill=WHITE)

    _draw_pill(draw, ws.get("category", "WORKSHOP").upper(), x=116, y=img_top + 22, font=f_small, bg=MONGEL_PLUM, fg=MONGEL_CREAM)

    # Matched Mongel Mascot peeking in bottom-right of photo frame
    if mascot_path and mascot_path != main_logo_path:
        draw.ellipse((w - 280, img_bottom - 170, w - 82, img_bottom + 28), fill=MONGEL_CREAM, outline=MONGEL_NAVY, width=4)
        _paste_logo(poster, mascot_path, (w - 262, img_bottom - 152, 162, 162), tint=MONGEL_NAVY)

    y = img_bottom + 36
    title_str = ws.get("title", "")
    poster_title_font = _font(50, style="sans", bold=True) if len(title_str) > 34 else f_title
    poster_title_lh = 58 if len(title_str) > 34 else 70
    poster_title_chars = 32 if len(title_str) > 34 else 26
    y = _draw_wrapped(draw, title_str, x=90, y=y, font=poster_title_font, fill=MONGEL_NAVY, width_chars=poster_title_chars, line_height=poster_title_lh, max_lines=3)
    y += 10
    y = _draw_wrapped(draw, ws.get("subtitle", ""), x=90, y=y, font=f_sub, fill=MONGEL_MUTED, width_chars=48, line_height=38, max_lines=2)

    # Velvet Plum Bottom Info + Scannable QR Box
    box_top = h - 410
    draw.rounded_rectangle((84, box_top, w - 84, h - 78), radius=28, fill=MONGEL_PLUM)

    draw.text((126, box_top + 34), "TARİH & SAAT", font=f_small, fill=MONGEL_SKY)
    draw.text((126, box_top + 68), ws.get("suggested_day_time", ""), font=f_bold, fill=MONGEL_CREAM)

    draw.text((126, box_top + 132), "KATILIM & MONGEL İKRAMI", font=f_small, fill=MONGEL_SKY)
    draw.text((126, box_top + 166), f"{ws.get('suggested_price_try', '')} TL  •  Kontenjan {ws.get('capacity_max', 12)} kişi", font=f_bold, fill=MONGEL_CREAM)
    _draw_wrapped(draw, ws.get("cafe_pairing", ""), x=126, y=box_top + 214, font=_font(24), fill=MONGEL_SKY, width_chars=40, line_height=34, max_lines=2)

    qr_img = _make_qr(qr_target, size=206)
    qr_x = w - 84 - 246
    qr_y = box_top + 28
    draw.rounded_rectangle((qr_x - 10, qr_y - 10, qr_x + 216, qr_y + 216), radius=18, fill=MONGEL_CREAM)
    poster.alpha_composite(qr_img, dest=(qr_x, qr_y))
    qr_label = f"Kayıt için okut"
    ql_font = _font(20, bold=True)
    ql_w = draw.textbbox((0, 0), qr_label, font=ql_font)[2]
    draw.text((qr_x + (206 - ql_w) // 2, qr_y + 226), qr_label, font=ql_font, fill=MONGEL_CREAM)
    hd_font = _font(19, bold=True)
    hd_w = draw.textbbox((0, 0), handle, font=hd_font)[2]
    draw.text((qr_x + (206 - hd_w) // 2, qr_y + 252), handle, font=hd_font, fill=MONGEL_SKY)

    filename = f"poster_a4_pkg{pkg['id']}_{uuid.uuid4().hex[:8]}.png"
    poster.convert("RGB").save(IMAGES_DIR / filename, format="PNG", optimize=True)
    return f"/media/images/{filename}"


def generate_monthly_calendar_posters(
    *,
    title: str,
    subtitle: str,
    packages: list[dict[str, Any]],
    settings: dict[str, Any],
    logo_asset: Optional[dict[str, Any]] = None,
    booking_url: Optional[str] = None,
) -> dict[str, str]:
    """Generate MONGEL COFFEE Monthly Calendar (4:5 Instagram Feed + A4 Print QR Poster)."""
    ensure_dirs()
    cafe_name = settings.get("cafe_name") or "Mongel Coffee"
    handle = settings.get("instagram_handle") or "@mongelcoffee"
    city = settings.get("city_district") or ""
    logo_path = logo_asset["ready_path"] if logo_asset else None
    qr_target = _resolve_booking_url(settings, booking_url)
    selected = packages[:6]

    def _render(w: int, h: int, include_qr: bool, tag: str) -> str:
        canvas = Image.new("RGBA", (w, h), MONGEL_CREAM + (255,))
        draw = ImageDraw.Draw(canvas)
        header_h = 260 if not include_qr else 300
        draw.rectangle((0, 0, w, header_h), fill=MONGEL_NAVY)

        f_title = _font(52 if not include_qr else 58, style="sans", bold=True)
        f_hand = _font(32 if not include_qr else 36, style="hand")
        f_item_title = _font(28 if not include_qr else 31, style="sans", bold=True)
        f_meta = _font(21 if not include_qr else 24, style="sans", bold=True)
        f_small = _font(20 if not include_qr else 23, style="sans")

        _draw_pill(draw, f"{cafe_name.upper()}  •  SAVORED WITH SOUL", x=68, y=42, font=f_meta, bg=MONGEL_PLUM, fg=MONGEL_CREAM)
        if logo_path:
            box_sz = 160 if not include_qr else 184
            draw.rounded_rectangle((w - 68 - box_sz, 44, w - 68, 44 + box_sz), radius=32, fill=MONGEL_CREAM)
            _paste_logo(canvas, logo_path, (w - 58 - box_sz, 54, box_sz - 20, box_sz - 20), tint=MONGEL_NAVY)

        y = 104
        y = _draw_wrapped(draw, title, x=68, y=y, font=f_title, fill=MONGEL_CREAM, width_chars=22, line_height=62, max_lines=2)
        if subtitle:
            draw.text((68, min(header_h - 46, y + 6)), subtitle[:54], font=f_hand, fill=MONGEL_SKY)

        y = header_h + 28
        footer_h = 244 if include_qr else 124
        avail_h = (h - footer_h) - y
        n = max(1, len(selected))
        gap = 16
        card_h = min(186, max(120, (avail_h - gap * (n - 1)) // n))

        for pkg in selected:
            ws = pkg["workshop"]
            draw.rounded_rectangle((64, y, w - 64, y + card_h), radius=24, fill=WHITE, outline=MONGEL_SKY, width=3)

            thumb_size = card_h - 24
            feed_path = _resolve_image_path(pkg.get("feed_image_url"))
            tx, ty = 78, y + 12
            if feed_path:
                with Image.open(feed_path) as src:
                    th = ImageOps.fit(src.convert("RGB"), (thumb_size, thumb_size), Image.Resampling.LANCZOS)
                canvas.paste(th, (tx, ty))
            else:
                draw.rounded_rectangle((tx, ty, tx + thumb_size, ty + thumb_size), radius=14, fill=MONGEL_SKY)

            text_x = tx + thumb_size + 24
            draw.text((text_x, y + 16), f"{ws.get('suggested_day_time', '')}  •  {ws.get('category', '')}", font=f_meta, fill=MONGEL_PLUM)
            _draw_wrapped(draw, ws.get("title", ""), x=text_x, y=y + 50, font=f_item_title, fill=MONGEL_NAVY, width_chars=29, line_height=35, max_lines=2)

            price_txt = f"{ws.get('suggested_price_try', '')} TL"
            bbox = draw.textbbox((0, 0), price_txt, font=f_meta)
            pw = (bbox[2] - bbox[0]) + 34
            draw.rounded_rectangle((w - 86 - pw, y + (card_h - 48) // 2, w - 86, y + (card_h + 48) // 2), radius=24, fill=MONGEL_NAVY)
            draw.text((w - 86 - pw + 17, y + (card_h - 28) // 2), price_txt, font=f_meta, fill=MONGEL_CREAM)

            y += card_h + gap

        fy = h - footer_h + 20
        if include_qr:
            draw.rounded_rectangle((64, fy, w - 64, h - 52), radius=24, fill=MONGEL_PLUM)
            draw.text((100, fy + 32), "KONTENJANLAR SINIRLIDIR", font=f_meta, fill=MONGEL_SKY)
            draw.text((100, fy + 68), f"Kayıt & Detaylar: {handle}", font=_font(34, style="sans", bold=True), fill=MONGEL_CREAM)
            draw.text((100, fy + 122), f"{cafe_name} • {city} • Savored with Soul", font=f_small, fill=MONGEL_SKY)
            qr_img = _make_qr(qr_target, size=148)
            draw.rounded_rectangle((w - 64 - 182, fy + 12, w - 64 - 22, fy + 172), radius=14, fill=MONGEL_CREAM)
            canvas.alpha_composite(qr_img, dest=(w - 64 - 176, fy + 18))
        else:
            draw.rounded_rectangle((64, fy, w - 64, h - 46), radius=22, fill=MONGEL_PLUM)
            draw.text((98, fy + 22), f"Kayıt için DM: {handle}  •  {cafe_name} ({city})", font=f_meta, fill=MONGEL_CREAM)

        fname = f"calendar_{tag}_{uuid.uuid4().hex[:8]}.png"
        canvas.convert("RGB").save(IMAGES_DIR / fname, format="PNG", optimize=True)
        return f"/media/images/{fname}"

    return {
        "instagram_url": _render(1080, 1350, include_qr=False, tag="ig4x5"),
        "print_qr_url": _render(1240, 1754, include_qr=True, tag="a4qr"),
    }


def generate_mongel_branded_visual(
    *,
    pkg: dict[str, Any],
    settings: dict[str, Any],
    variant: str = "feed",
    logo_asset: Optional[dict[str, Any]] = None,
    all_logos: Optional[list[dict[str, Any]]] = None,
    custom_note: Optional[str] = None,
) -> tuple[str, Optional[str]]:
    """Generate an instant, quota-free MONGEL COFFEE branded 4:5 Feed or 9:16 Story graphic poster.

    Used both on-demand and as an automatic fallback whenever Nano Banana hits HTTP 429 quota limits.
    Returns (image_url, matched_mascot_name).
    """
    ensure_dirs()
    ws = pkg["workshop"]
    cafe_name = settings.get("cafe_name") or "Mongel Coffee"
    handle = settings.get("instagram_handle") or "@mongelcoffee"
    city = settings.get("city_district") or ""

    logos = all_logos or []
    mascot = logo_asset or pick_best_logo_for_workshop(
        category=ws.get("category", ""),
        title=ws.get("title", ""),
        logos=logos,
    )
    main_logo = _find_main_brand_logo(logos, mascot)
    mascot_path = mascot["ready_path"] if mascot else None
    main_logo_path = main_logo["ready_path"] if main_logo else mascot_path

    is_story = variant == "story"
    w, h = (1080, 1920) if is_story else (1080, 1350)
    canvas = Image.new("RGBA", (w, h), MONGEL_CREAM + (255,))
    draw = ImageDraw.Draw(canvas)

    # Subtle Mongel brand geometric background accents
    if is_story:
        # Leave generous calm top & bottom space for Instagram Story stickers
        draw.rectangle((0, 0, w, 170), fill=MONGEL_NAVY)
        draw.rectangle((0, h - 180, w, h), fill=MONGEL_PLUM)
        draw.rounded_rectangle((46, 210, w - 46, h - 220), radius=42, fill=WHITE, outline=MONGEL_SKY, width=4)
    else:
        draw.rectangle((0, 0, w, 160), fill=MONGEL_NAVY)
        draw.rectangle((36, 36, w - 36, h - 36), outline=MONGEL_SKY, width=3)

    f_h1 = _font(54 if is_story else 50, style="sans", bold=True)
    f_hand = _font(40 if is_story else 36, style="hand")
    f_sub = _font(30 if is_story else 28, style="sans")
    f_bold = _font(30 if is_story else 28, style="sans", bold=True)
    f_small = _font(23, style="sans", bold=True)

    # Header bar
    draw.text((76, 46), cafe_name.upper(), font=_font(38, style="sans", bold=True), fill=MONGEL_CREAM)
    draw.text((76, 98), "Savored with Soul", font=_font(32, style="hand"), fill=MONGEL_SKY)
    if main_logo_path:
        draw.rounded_rectangle((w - 190, 22, w - 62, 150), radius=26, fill=MONGEL_CREAM)
        _paste_logo(canvas, main_logo_path, (w - 180, 32, 108, 108), tint=MONGEL_NAVY)

    # Centerpiece Sky Blue Halo Arch with Matched Mongel Winged-Monkey Mascot
    if is_story:
        arch_top, arch_bottom = 310, 930
        _draw_pill(draw, f"{ws.get('category', 'ATÖLYE').upper()}  •  {city.upper()}", x=86, y=242, font=f_small, bg=MONGEL_PLUM, fg=MONGEL_CREAM)
    else:
        arch_top, arch_bottom = 216, 700
        _draw_pill(draw, f"{ws.get('category', 'ATÖLYE').upper()}  •  {city.upper()}", x=76, y=184, font=f_small, bg=MONGEL_PLUM, fg=MONGEL_CREAM)
        arch_top = 250

    cx = w // 2
    rad_x = 340 if is_story else 270
    rad_y = (arch_bottom - arch_top) // 2
    cy = (arch_top + arch_bottom) // 2
    draw.rounded_rectangle(
        (cx - rad_x, arch_top, cx + rad_x, arch_bottom),
        radius=min(rad_x, rad_y),
        fill=MONGEL_SKY,
        outline=MONGEL_NAVY,
        width=4,
    )
    if mascot_path:
        m_pad = 48 if is_story else 36
        _paste_logo(
            canvas,
            mascot_path,
            (cx - rad_x + m_pad, arch_top + m_pad, (rad_x - m_pad) * 2, (arch_bottom - arch_top) - m_pad * 2),
            tint=MONGEL_NAVY,
        )

    # Title & Subtitle block
    y = arch_bottom + (54 if is_story else 36)
    tx = 92 if is_story else 76
    title_str = ws.get("title", "")
    title_chars = 26 if len(title_str) > 34 else 22
    y = _draw_wrapped(draw, title_str, x=tx, y=y, font=f_h1, fill=MONGEL_NAVY, width_chars=title_chars, line_height=62, max_lines=3)
    y += 10
    y = _draw_wrapped(draw, ws.get("subtitle", ""), x=tx, y=y, font=f_sub, fill=MONGEL_MUTED, width_chars=42, line_height=38, max_lines=3)

    # Details pill card
    card_top = (h - 490) if is_story else (h - 245)
    card_bot = (h - 256) if is_story else (h - 72)
    draw.rounded_rectangle((tx, card_top, w - tx, card_bot), radius=26, fill=MONGEL_NAVY)
    draw.text((tx + 34, card_top + 26), "TARİH & SAAT", font=f_small, fill=MONGEL_SKY)
    draw.text((tx + 34, card_top + 58), ws.get("suggested_day_time", ""), font=f_bold, fill=MONGEL_CREAM)

    draw.text((tx + 34, card_top + 112), f"{ws.get('suggested_price_try', '')} TL  •  Kontenjan {ws.get('capacity_max', 12)} kişi", font=f_bold, fill=MONGEL_SKY)
    if custom_note and is_story:
        draw.text((tx + 34, card_top + 162), textwrap.shorten(custom_note, width=48, placeholder="..."), font=_font(24, style="hand"), fill=MONGEL_CREAM)
    elif ws.get("cafe_pairing") and is_story:
        _draw_wrapped(draw, ws["cafe_pairing"], x=tx + 34, y=card_top + 158, font=_font(23), fill=MONGEL_CREAM, width_chars=44, line_height=30, max_lines=2)

    if is_story:
        draw.text((tx, h - 122), f"Kayıt için DM: {handle}", font=f_bold, fill=MONGEL_CREAM)
        draw.text((w - 310, h - 118), "Savored with Soul", font=_font(30, style="hand"), fill=MONGEL_SKY)

    fname = f"mongel_branded_{variant}_pkg{pkg['id']}_{uuid.uuid4().hex[:8]}.png"
    canvas.convert("RGB").save(IMAGES_DIR / fname, format="PNG", optimize=True)
    return f"/media/images/{fname}", (mascot["name"] if mascot else None)


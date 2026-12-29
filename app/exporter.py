"""Builds ready-to-post Instagram & Workshop ZIP packages with printable HTML guides."""

from __future__ import annotations

import html
import io
import re
import zipfile
from pathlib import Path
from typing import Any

from app.database import IMAGES_DIR
from app.finance import compute_workshop_finance


def _slugify(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    cleaned = text.translate(tr_map).lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return cleaned[:48] or "workshop"


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _resolve_media_file(media_url: str | None) -> Path | None:
    if not media_url or not media_url.startswith("/media/images/"):
        return None
    filename = media_url.replace("/media/images/", "", 1)
    candidate = (IMAGES_DIR / filename).resolve()
    if candidate.parent != IMAGES_DIR.resolve() or not candidate.exists():
        return None
    return candidate


HTML_STYLE = """
:root {
  --bg: #FCFCEF;
  --card: #FFFFFF;
  --border: #C9D9F1;
  --ink: #20284C;
  --muted: #586080;
  --terra: #3D1534;
  --sage: #20284C;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 32px 20px 60px;
  background: var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  line-height: 1.6;
}
.page {
  max-width: 860px;
  margin: 0 auto;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 18px;
  padding: 36px 40px;
  box-shadow: 0 10px 30px rgba(38, 30, 25, 0.06);
}
.topbar {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  border-bottom: 1px solid var(--border);
  padding-bottom: 18px;
  margin-bottom: 24px;
}
.kicker {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--terra);
  margin-bottom: 6px;
}
h1 {
  margin: 0;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 28px;
  line-height: 1.25;
}
h2 {
  font-family: Georgia, "Times New Roman", serif;
  font-size: 20px;
  margin: 28px 0 12px;
  color: var(--ink);
  border-left: 4px solid var(--terra);
  padding-left: 12px;
}
.subtitle { margin: 8px 0 0; color: var(--muted); font-size: 15px; }
.print-btn {
  background: var(--terra);
  color: #FFFDF9;
  border: none;
  border-radius: 10px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.print-btn:hover { background: #A64E2D; }
.meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
  margin: 18px 0;
}
.meta-box {
  background: #FAF6EF;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px 14px;
}
.meta-box small {
  display: block;
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
}
.meta-box strong { font-size: 14px; }
.card {
  background: #FAF6EF;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  margin-bottom: 10px;
}
.card strong { display: block; margin-bottom: 4px; }
.card small { display: block; margin-top: 6px; color: var(--muted); }
.caption-box {
  white-space: pre-wrap;
  background: #FAF6EF;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 18px;
  font-size: 14.5px;
}
.tags {
  margin-top: 10px;
  color: var(--sage);
  font-weight: 600;
  font-size: 13.5px;
}
.checklist { list-style: none; padding: 0; margin: 0; }
.checklist li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 12px;
  background: #FAF6EF;
  border: 1px solid var(--border);
  border-radius: 10px;
  margin-bottom: 8px;
}
.checklist input[type="checkbox"] {
  margin-top: 4px;
  width: 16px;
  height: 16px;
  accent-color: var(--sage);
}
.visuals-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px;
  margin: 18px 0;
}
.visual-card {
  border: 1px solid var(--border);
  border-radius: 12px;
  overflow: hidden;
  background: #FFFFFF;
}
.visual-card img { width: 100%; display: block; }
.visual-card span {
  display: block;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
}
@media print {
  body { background: #FFFFFF; padding: 0; }
  .page { box-shadow: none; border: none; padding: 0; }
  .print-btn { display: none; }
}
"""


def _render_instagram_html(
    ws: dict[str, Any],
    ig: dict[str, Any],
    feed_arcname: str | None,
    story_arcname: str | None,
) -> str:
    hashtags_str = " ".join(ig.get("hashtags", []))
    visuals_html = ""
    if feed_arcname or story_arcname:
        cards = []
        if feed_arcname:
            cards.append(
                f'<div class="visual-card"><img src="{_esc(feed_arcname)}" alt="Instagram Feed" />'
                f'<span>Instagram Feed Görseli ({_esc(feed_arcname)})</span></div>'
            )
        if story_arcname:
            cards.append(
                f'<div class="visual-card"><img src="{_esc(story_arcname)}" alt="Instagram Story" />'
                f'<span>Instagram Story Görseli ({_esc(story_arcname)})</span></div>'
            )
        visuals_html = f'<h2>Hazır Görseller</h2><div class="visuals-row">{"".join(cards)}</div>'

    slides_html = "".join(
        f'<div class="card"><strong>Slayt {_esc(s.get("slide_number"))} — {_esc(s.get("headline"))}</strong>'
        f'<div>{_esc(s.get("body_text"))}</div>'
        f'<small>Görsel Yönü: {_esc(s.get("visual_direction"))}</small></div>'
        for s in ig.get("carousel_slides", [])
    )

    stories_html = "".join(
        f'<div class="card"><strong>Kare {_esc(f.get("frame_number"))} • {_esc(f.get("interactive_element"))}</strong>'
        f'<div>{_esc(f.get("copy_text"))}</div>'
        f'<small>Sahne Notu: {_esc(f.get("visual_note"))}</small></div>'
        for f in ig.get("story_sequence", [])
    )

    reels = ig.get("reels_idea") or {}
    shots_html = "".join(f"<li>{_esc(s)}</li>" for s in reels.get("shot_list", []))
    screen_html = "".join(f"<li>{_esc(t)}</li>" for t in reels.get("on_screen_text", []))

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(ws.get("title"))} — Instagram İçerik Planı</title>
  <style>{HTML_STYLE}</style>
</head>
<body>
  <div class="page">
    <div class="topbar">
      <div>
        <span class="kicker">Atelier Workshop Studio • Instagram Paketi</span>
        <h1>{_esc(ws.get("title"))}</h1>
        <p class="subtitle">{_esc(ws.get("subtitle"))}</p>
      </div>
      <button class="print-btn" onclick="window.print()">Yazdır / PDF Kaydet</button>
    </div>

    <div class="meta-grid">
      <div class="meta-box"><small>Açılış Kancası (Hook)</small><strong>{_esc(ig.get("hook_line"))}</strong></div>
      <div class="meta-box"><small>Önerilen Paylaşım Zamanı</small><strong>{_esc(ig.get("best_posting_time"))}</strong></div>
    </div>

    {visuals_html}

    <h2>Instagram Post Metni &amp; Hashtagler</h2>
    <div class="caption-box">{_esc(ig.get("caption"))}</div>
    <div class="tags">{_esc(hashtags_str)}</div>

    <h2>4 Slaytlık Carousel Planı</h2>
    {slides_html}

    <h2>3 Karelik Etkileşimli Story Akışı</h2>
    {stories_html}

    <h2>Reels Senaryosu (15-20 sn)</h2>
    <div class="meta-grid">
      <div class="meta-box"><small>İlk 3 Saniye Kanca</small><strong>{_esc(reels.get("hook_0_3s"))}</strong></div>
      <div class="meta-box"><small>Ses / Müzik Atmosferi</small><strong>{_esc(reels.get("audio_vibe"))}</strong></div>
    </div>
    <div class="card">
      <strong>Çekim Planı</strong>
      <ul>{shots_html}</ul>
    </div>
    <div class="card">
      <strong>Ekran Yazıları</strong>
      <ul>{screen_html}</ul>
    </div>
  </div>
</body>
</html>
"""


def _render_ops_html(ws: dict[str, Any], finance_raw: dict[str, Any] | None = None) -> str:
    fin = compute_workshop_finance(ws, finance_raw)
    sc60 = fin["scenarios"]["occ_60"]
    sc100 = fin["scenarios"]["occ_100"]
    be = f'{fin["break_even_attendees"]} kişi' if fin["break_even_attendees"] is not None else "Fiyat maliyeti karşılamıyor"
    finance_section = f"""
    <h2>Kâr &amp; Doluluk Hesabı ({_esc(fin["health_label"])})</h2>
    <div class="meta-grid">
      <div class="meta-box"><small>Başabaş (Masraf Çıkışı)</small><strong>{_esc(be)}</strong></div>
      <div class="meta-box"><small>Kişi Başı Katkı Payı</small><strong>{fin["contribution_per_person_try"]:,} TL</strong></div>
      <div class="meta-box"><small>%60 Doluluk ({sc60["attendees"]} kişi) Net Kâr</small><strong>{sc60["net_profit_try"]:,} TL (%{sc60["margin_pct"]})</strong></div>
      <div class="meta-box"><small>%100 Doluluk ({sc100["attendees"]} kişi) Net Kâr</small><strong>{sc100["net_profit_try"]:,} TL (%{sc100["margin_pct"]})</strong></div>
    </div>
    """
    materials_html = "".join(
        f'<li><input type="checkbox" /><span>{_esc(item)}</span></li>'
        for item in ws.get("materials_list", [])
    )
    highlights_html = "".join(f"<li>{_esc(h)}</li>" for h in ws.get("experience_highlights", []))
    twists_list = ws.get("creative_twists") or []
    twists_html = (
        f'<h2>Fikri Geliştiren Yaratıcı Dokunuşlar</h2><div class="card"><ul>'
        + "".join(f"<li>{_esc(t)}</li>" for t in twists_list)
        + "</ul></div>"
        if twists_list
        else ""
    )
    local_range = ws.get("local_price_range_try") or "Bölge ortalamasına göre önerildi"
    duo_price = f'{ws["duo_ticket_price_try"]} TL (2 kişi)' if ws.get("duo_ticket_price_try") else "—"
    pricing_note = ws.get("pricing_rationale") or ""
    pricing_section = (
        f'<h2>Bölgeye Göre Fiyatlandırma Analizi</h2><div class="card">{_esc(pricing_note)}</div>'
        if pricing_note
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(ws.get("title"))} — Workshop Operasyon Planı</title>
  <style>{HTML_STYLE}</style>
</head>
<body>
  <div class="page">
    <div class="topbar">
      <div>
        <span class="kicker">Atelier Workshop Studio • Operasyon &amp; Hazırlık Rehberi</span>
        <h1>{_esc(ws.get("title"))}</h1>
        <p class="subtitle">{_esc(ws.get("subtitle"))}</p>
      </div>
      <button class="print-btn" onclick="window.print()">Yazdır / PDF Kaydet</button>
    </div>

    <div class="meta-grid">
      <div class="meta-box"><small>Kategori &amp; Trend Skoru</small><strong>{_esc(ws.get("category"))} • {_esc(ws.get("trend_score"))}/100</strong></div>
      <div class="meta-box"><small>Önerilen Gün / Saat</small><strong>{_esc(ws.get("suggested_day_time"))}</strong></div>
      <div class="meta-box"><small>Süre &amp; Kontenjan</small><strong>{_esc(ws.get("duration_minutes"))} dk • {_esc(ws.get("capacity_min"))}-{_esc(ws.get("capacity_max"))} kişi</strong></div>
      <div class="meta-box"><small>Önerilen Katılım Ücreti</small><strong>{_esc(ws.get("suggested_price_try"))} TL</strong></div>
      <div class="meta-box"><small>Bölgedeki Piyasa Aralığı</small><strong>{_esc(local_range)}</strong></div>
      <div class="meta-box"><small>İkili Bilet (Arkadaşınla Gel)</small><strong>{_esc(duo_price)}</strong></div>
      <div class="meta-box"><small>Kafe İkram Eşleşmesi</small><strong>{_esc(ws.get("cafe_pairing"))}</strong></div>
      <div class="meta-box"><small>Hedef Kitle</small><strong>{_esc(ws.get("target_audience"))}</strong></div>
    </div>

    {pricing_section}

    {finance_section}

    <h2>Neden Bu Dönemde Tutacak?</h2>
    <div class="card">{_esc(ws.get("why_now"))}</div>

    {twists_html}

    <h2>Malzeme &amp; Hazırlık Kontrol Listesi</h2>
    <ul class="checklist">{materials_html}</ul>

    <h2>Katılımcı Deneyimi &amp; Çıktılar</h2>
    <div class="card"><ul>{highlights_html}</ul></div>

    <h2>Eğitmen Akış Notu</h2>
    <div class="card">{_esc(ws.get("instructor_brief"))}</div>
  </div>
</body>
</html>
"""


def _render_guide_html(ws: dict[str, Any], guide: dict[str, Any]) -> str:
    prep_html = "".join(
        f'<li><input type="checkbox" /><span>{_esc(item)}</span></li>'
        for item in guide.get("prep_before_workshop", [])
    )
    mats_html = "".join(
        f'<div class="card">'
        f'<strong>{_esc(m.get("name"))} <span style="color:var(--terra); font-weight:600;">({ _esc(m.get("quantity_per_person")) })</span></strong>'
        f'<div><b>Nasıl Kullanılır:</b> {_esc(m.get("how_to_use"))}</div>'
        f'<small><b>Püf Noktası / Güvenlik:</b> {_esc(m.get("pro_tip_or_safety"))}</small>'
        f'</div>'
        for m in guide.get("detailed_materials", [])
    )
    steps_html = "".join(
        f'<div class="card">'
        f'<strong>Adım {_esc(st.get("step_number"))} — {_esc(st.get("title"))} ({_esc(st.get("duration_minutes"))} dk)</strong>'
        f'<div>{_esc(st.get("instructions"))}</div>'
        f'<small><b>Eğitmen İpucu:</b> {_esc(st.get("facilitator_tip"))}</small>'
        f'</div>'
        for st in guide.get("step_by_step_guide", [])
    )
    mistakes_html = "".join(f"<li>{_esc(x)}</li>" for x in guide.get("common_mistakes", []))

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(ws.get("title"))} — Yapım &amp; Malzeme Kullanım Rehberi</title>
  <style>{HTML_STYLE}</style>
</head>
<body>
  <div class="page">
    <div class="topbar">
      <div>
        <span class="kicker">Mongel Coffee • Atölye Teknik Eğitmeni &amp; Malzeme Rehberi</span>
        <h1>{_esc(ws.get("title"))}</h1>
        <p class="subtitle">{_esc(guide.get("overview") or ws.get("subtitle"))}</p>
      </div>
      <button class="print-btn" onclick="window.print()">Yazdır / PDF Kaydet</button>
    </div>

    <h2>Atölye Öncesi Masa Hazırlığı (30-60 dk Önce)</h2>
    <ul class="checklist">{prep_html}</ul>

    <h2>Detaylı Malzeme Listesi &amp; Nasıl Kullanılır?</h2>
    {mats_html}

    <h2>Adım Adım Yapım Aşamaları</h2>
    {steps_html}

    <h2>Sık Yapılan Hatalar &amp; Anında Kurtarma</h2>
    <div class="card"><ul>{mistakes_html}</ul></div>

    <h2>Temizlik, Kurutma &amp; Teslim Bakım Notu</h2>
    <div class="card">{_esc(guide.get("cleanup_and_aftercare"))}</div>
  </div>
</body>
</html>
"""


def build_package_zip(pkg: dict[str, Any]) -> tuple[bytes, str]:
    """Package visuals, copy, and clickable printable HTML guides into a ZIP."""
    ws = pkg["workshop"]
    ig = pkg["instagram"]
    slug = _slugify(ws.get("title", "workshop"))
    zip_filename = f"atelier_pkg_{pkg['id']}_{slug}.zip"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        feed_file = _resolve_media_file(pkg.get("feed_image_url"))
        feed_arcname: str | None = None
        if feed_file:
            feed_arcname = f"01_instagram_feed_4x5{feed_file.suffix}"
            zf.write(feed_file, arcname=feed_arcname)

        story_file = _resolve_media_file(pkg.get("story_image_url"))
        story_arcname: str | None = None
        if story_file:
            story_arcname = f"02_instagram_story_9x16{story_file.suffix}"
            zf.write(story_file, arcname=story_arcname)

        hashtags_str = " ".join(ig.get("hashtags", []))
        post_txt = (
            f"WORKSHOP: {ws.get('title', '')}\n"
            f"ONERILEN PAYLASIM ZAMANI: {ig.get('best_posting_time', '')}\n"
            f"{'=' * 60}\n\n"
            f"{ig.get('caption', '')}\n\n"
            f"{hashtags_str}\n"
        )
        zf.writestr("03_instagram_post_metni.txt", post_txt.encode("utf-8"))

        ig_html = _render_instagram_html(ws, ig, feed_arcname, story_arcname)
        zf.writestr("04_instagram_icerik_plani.html", ig_html.encode("utf-8"))

        ops_html = _render_ops_html(ws, pkg.get("finance"))
        zf.writestr("05_workshop_operasyon_plani.html", ops_html.encode("utf-8"))

        for idx, c_url in enumerate(pkg.get("carousel_urls") or [], start=1):
            c_file = _resolve_media_file(c_url)
            if c_file:
                zf.write(c_file, arcname=f"06_carousel_slayt_{idx}{c_file.suffix}")

        poster_file = _resolve_media_file(pkg.get("poster_image_url"))
        if poster_file:
            zf.write(poster_file, arcname=f"07_kafe_cam_afisi_a4_qr{poster_file.suffix}")

        guide = pkg.get("guide") or {}
        if guide and (guide.get("detailed_materials") or guide.get("step_by_step_guide")):
            guide_html = _render_guide_html(ws, guide)
            zf.writestr("08_yapim_ve_malzeme_rehberi.html", guide_html.encode("utf-8"))

    return buf.getvalue(), zip_filename

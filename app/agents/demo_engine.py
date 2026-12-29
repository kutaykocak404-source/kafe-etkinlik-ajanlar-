"""Demo / offline preview engine + bespoke Pillow editorial poster renderer."""

from __future__ import annotations

import textwrap
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

from app.database import IMAGES_DIR, ensure_dirs
from app.schemas import (
    CafeSettings,
    CarouselSlide,
    InstagramContentPackage,
    ReelsIdea,
    StoryFrame,
    TrendItem,
    TrendReportStructured,
    WorkshopProposal,
)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/georgia.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


PALETTES = [
    {"bg": (245, 238, 228), "accent": (196, 99, 62), "secondary": (90, 112, 88), "ink": (42, 33, 28), "card": (253, 249, 243)},
    {"bg": (239, 235, 226), "accent": (140, 82, 62), "secondary": (193, 154, 107), "ink": (38, 32, 29), "card": (250, 247, 241)},
    {"bg": (241, 243, 236), "accent": (83, 109, 89), "secondary": (196, 117, 74), "ink": (34, 41, 36), "card": (252, 252, 248)},
    {"bg": (246, 235, 228), "accent": (166, 75, 62), "secondary": (78, 97, 110), "ink": (45, 31, 29), "card": (254, 250, 247)},
]


def render_editorial_poster(
    *,
    title: str,
    subtitle: str,
    category: str,
    cafe_name: str,
    day_time: str,
    pairing: str,
    variant: str = "feed",
    palette_idx: int = 0,
    custom_note: Optional[str] = None,
) -> str:
    """Render an authentic warm art-atelier Instagram preview poster (4:5 or 9:16)."""
    ensure_dirs()
    width, height = (1080, 1350) if variant == "feed" else (1080, 1920)
    pal = PALETTES[palette_idx % len(PALETTES)]

    img = Image.new("RGB", (width, height), pal["bg"])
    draw = ImageDraw.Draw(img)

    # Organic geometric art-atelier motifs
    draw.ellipse((-120, -100, 560, 580), fill=pal["card"])
    draw.ellipse((width - 420, height - 480, width + 180, height + 140), fill=pal["secondary"])
    draw.rounded_rectangle(
        (width - 310, 110, width - 80, 440),
        radius=110,
        fill=pal["accent"],
    )

    # Subtle arch frame in center-top
    arch_top = 150 if variant == "feed" else 340
    arch_bottom = 650 if variant == "feed" else 1020
    draw.rounded_rectangle(
        (96, arch_top, width - 96, arch_bottom),
        radius=220,
        fill=pal["card"],
        outline=pal["ink"],
        width=3,
    )

    # Abstract ceramic vase / botanical illustration inside arch
    cx = width // 2
    cy = (arch_top + arch_bottom) // 2 + 20
    # Vase body
    draw.ellipse((cx - 115, cy - 55, cx + 115, cy + 160), fill=pal["accent"])
    draw.rounded_rectangle((cx - 48, cy - 125, cx + 48, cy - 20), radius=24, fill=pal["accent"])
    draw.ellipse((cx - 60, cy - 135, cx + 60, cy - 100), fill=pal["ink"])
    # Botanical stems & leaves
    draw.line((cx - 10, cy - 120, cx - 85, cy - 230), fill=pal["secondary"], width=7)
    draw.line((cx + 10, cy - 120, cx + 95, cy - 220), fill=pal["secondary"], width=7)
    draw.ellipse((cx - 140, cy - 255, cx - 50, cy - 195), fill=pal["secondary"])
    draw.ellipse((cx + 45, cy - 250, cx + 145, cy - 185), fill=pal["secondary"])
    draw.ellipse((cx - 25, cy - 270, cx + 35, cy - 190), fill=pal["ink"])

    # Outer thin editorial border
    draw.rectangle((42, 42, width - 42, height - 42), outline=pal["ink"], width=2)

    # Fonts
    font_kicker = _load_font(28, bold=True)
    font_title = _load_font(62 if variant == "feed" else 68, bold=True)
    font_sub = _load_font(32, bold=False)
    font_meta = _load_font(28, bold=True)
    font_small = _load_font(24, bold=False)

    # Top header
    draw.text((88, 76), cafe_name.upper(), fill=pal["ink"], font=font_kicker)
    badge_text = f"  {category.upper()}  "
    bbox = draw.textbbox((0, 0), badge_text, font=font_small)
    bw = bbox[2] - bbox[0] + 24
    bh = bbox[3] - bbox[1] + 18
    draw.rounded_rectangle((width - 88 - bw, 70, width - 88, 70 + bh), radius=24, fill=pal["ink"])
    draw.text((width - 88 - bw + 12, 77), badge_text, fill=pal["card"], font=font_small)

    # Editorial text block
    y = arch_bottom + 54
    wrapped_title = textwrap.wrap(title, width=22)[:3]
    for line in wrapped_title:
        draw.text((92, y), line, fill=pal["ink"], font=font_title)
        y += 74

    y += 14
    wrapped_sub = textwrap.wrap(subtitle, width=44)[:3]
    for line in wrapped_sub:
        draw.text((92, y), line, fill=pal["ink"], font=font_sub)
        y += 44

    # Footer info pill
    footer_y = height - 250 if variant == "feed" else height - 340
    draw.rounded_rectangle(
        (88, footer_y, width - 88, footer_y + 150),
        radius=28,
        fill=pal["card"],
        outline=pal["ink"],
        width=2,
    )
    draw.text((120, footer_y + 28), f"Tarih / Saat:  {day_time}", fill=pal["ink"], font=font_meta)
    pairing_short = textwrap.shorten(pairing, width=54, placeholder="...")
    draw.text((120, footer_y + 74), f"Ikram:  {pairing_short}", fill=pal["accent"], font=font_small)
    note_line = custom_note or "Demo Onizleme • Canli gorseller icin Gemini API anahtari ekleyin"
    draw.text((120, footer_y + 110), textwrap.shorten(note_line, width=62, placeholder="..."), fill=pal["secondary"], font=font_small)

    filename = f"demo_{variant}_{uuid.uuid4().hex[:10]}.png"
    out_path = IMAGES_DIR / filename
    img.save(out_path, format="PNG")
    return f"/media/images/{filename}"


def generate_demo_trend_report(settings: CafeSettings, custom_focus: str = "") -> tuple[TrendReportStructured, list[dict[str, str]]]:
    month_name = datetime.now().strftime("%B %Y")
    focus_note = f" Ozellikle '{custom_focus}' odagiyla sekillendirildi." if custom_focus else ""
    report = TrendReportStructured(
        week_theme=f"Yavas Sanat & Kahve Ritueli ({month_name})",
        executive_summary=(
            f"{settings.city_district} bolgesinde ucuncu nesil kafelerde dokunsal, ekrandan uzak ve eve kullanilabilir "
            f"bir obje goturulen butik sanat atolyeleri yuksek talep goruyor. Seramik kupa boyama/sekillendirme, "
            f"botanik soya mumu dokumu ve linol baski ile kisisellestirilmis bez canta atolyeleri en yuksek doluluk "
            f"oranina ulasiyor.{focus_note}"
        ),
        seasonal_hook=(
            "Kis/bahar gecis doneminde sicak ic mekan sosyallesmesi, 'arkadasinla gel & kahveni yudumla' ikili bilet "
            "kampanyalari ve hediye edilebilir el yapimi objeler donusum oranini %35'e kadar artiriyor."
        ),
        viral_instagram_formats=[
            "POV: Kahveni yudumlarken kendi seramik kupani sekillendirdigin o 2 saat (15 sn ASMR Reels)",
            "Once ham kil / sonra firinlanmis eser donusum Carousel'i",
            "Hangi atolyeyi acalim? Interaktif Story anketi + geri sayim cikartmasi",
            "Egitmen eliyle yakin plan doku (boya, balmumu, oyma) macro kesitleri",
        ],
        top_trends=[
            TrendItem(
                name="Matcha & Espresso Kupa El Sekillendirme",
                category="Seramik",
                momentum="Viral",
                summary="Cimdikleme (pinch pot) teknigiyle kulpsuz matcha kasesi veya espresso bardagi yapmak baslangic seviyesi icin cok kolay ve fotograflanabilir.",
                visual_aesthetic="Krem keten masa ortusu, ellerde dogal kil dokusu, yaninda buzlu matcha veya flat white, gun isigi golgeleri.",
            ),
            TrendItem(
                name="Botanik Soya Mumu & Kisisel Koku Karisimi",
                category="Mum Yapimi",
                momentum="Yukseliste",
                summary="Katilimcilar kendi koku notasini (incir, sedir, kahve cekirdegi, bergamot) secip kurutulmus ciceklerle seramik kaba mum dokuyor.",
                visual_aesthetic="Kehribar cam siseler, erimis krem soya mumu, kurutulmus portakal ve lavanta dallari, sicak altin saat isigi.",
            ),
            TrendItem(
                name="Linol Baski ile Bez Canta & Mini Poster",
                category="Linol Baski",
                momentum="Yukseliste",
                summary="Grafik oyma kalibi hazirlayip merdane ile murekkepleme sureci Reels icin muthis ASMR sesi ve tatmin edici baski anlari uretiyor.",
                visual_aesthetic="Terracotta ve koyu yesil baski murekkebi, oymali linolyum kalip, ham pamuk bez canta, yukaridan flatlay cekim.",
            ),
            TrendItem(
                name="Suluboya, Kahve Lekesi & Zine Kolaj Bulusmasi",
                category="Kolaj & Zine",
                momentum="Mevsimsel Firsat",
                summary="Resim bilgisi gerektirmeyen, vintage dergi kesikleri ve espresso yikamali suluboya ile kisisel mini sanat defteri uretilen rahatlatıcı aksam etkinligi.",
                visual_aesthetic="Dokulu suluboya kagidi, pirinc makas, vintage kupurler, espresso fincani ve yumusak aksam lambasi isigi.",
            ),
        ],
    )
    citations = [
        {"title": "Demo Modu: Canli Google Arama kaynaklari icin Gemini API anahtarinizi ekleyin", "url": "https://aistudio.google.com/apikey"},
    ]
    return report, citations


def generate_demo_workshops(settings: CafeSettings, count: int = 3, custom_focus: str = "") -> list[WorkshopProposal]:
    base = [
        WorkshopProposal(
            title="Kil & Kahve: El Sekillendirme Espresso Kupasi",
            subtitle="Kendi sabah kahve rituelin icin sifirdan el yapimi seramik kupa tasarla.",
            category="Seramik",
            trend_score=96,
            why_now="Dokunsal seramik deneyimleri ve 'kendi kupani yap' formati Instagram'da en yuksek kayit ve kaydetme oranina sahip kafe etkinligi.",
            target_audience="22-38 yas arasi kahve severler, ilk kez seramik deneyecek yaratim meraklilari ve arkadas gruplari",
            duration_minutes=150,
            capacity_min=6,
            capacity_max=12,
            suggested_price_try=1350,
            local_price_range_try=f"1.100 - 1.600 TL ({settings.city_district} çevresi)",
            pricing_rationale=(
                f"{settings.city_district} bölgesindeki butik seramik atölyeleri ortalama 1.250-1.550 TL bandında; "
                "özel kahve + tatlı ikramı dahil 1.350 TL hem ulaşılabilir hem sağlıklı kâr marjı sunar."
            ),
            duo_ticket_price_try=2500,
            creative_twists=[
                "Kupa tabanına katılımcının baş harfini veya kahve çekirdeği damgası basma köşesi ekleyin",
                "Fırınlanmış kupasını teslim almaya gelenlere o gün 1 filtre kahve ikram ederek 2. ziyareti garantileyin",
            ],
            suggested_day_time="Cumartesi 14:00 - 16:30",
            cafe_pairing="1 adet ozel demleme filtre kahve veya iced latte + taze tarcinli rulo dahil",
            materials_list=[
                "Kisi basi 500g yuksek derece stoneware seramik camuru",
                "Ahsap sekillendirme seti, sunger ve tel kesici",
                "Under-glaze pastel ve terracotta seramik boyalari",
                "Keten onluk ve masa koruyucu bez",
                "Firina tasima kutulari (biskuvi + sir pisirimi icin)",
            ],
            experience_highlights=[
                "Sifirdan 1 adet el yapimi espresso veya filtre kahve kupasi uretimi",
                "Kil ile stres atilan 2.5 saatlik telefonsuz yavas sanat deneyimi",
                "Pisirim sonrasi kafede kahve esliginde eseri teslim alma ritueli",
            ],
            instructor_brief="Ilk 15 dk kil yogurma ve cimdikleme teknigi gosterimi, 75 dk form ve kulp sekillendirme, son 45 dk yuzey dokusu ve astar boyama.",
        ),
        WorkshopProposal(
            title="Botanik Soya Mumu & Koku Atolyesi",
            subtitle="Dogal esansiyel yaglarla kendi imza ev kokunu harmanla, seramik kaba dok.",
            category="Mum Yapimi",
            trend_score=91,
            why_now="Temiz icerikli soya mumu ve kisisel koku tasarimi hem hediye arayisina hem de estetik ev dekoru trendine dogrudan hitap ediyor.",
            target_audience="Hafta ici aksam is cikisi rahatlamak isteyenler, ciftler ve tasarim odakli sehirli kitle",
            duration_minutes=120,
            capacity_min=6,
            capacity_max=14,
            suggested_price_try=1150,
            local_price_range_try=f"950 - 1.400 TL ({settings.city_district} çevresi)",
            pricing_rationale=(
                f"{settings.city_district} çevresinde standart mum dökümü 950-1.150 TL; seramik kap + doğal esans barı + "
                "içecek eşleşmesiyle 1.150 TL yüksek algılanan değer yaratır."
            ),
            duo_ticket_price_try=2150,
            creative_twists=[
                "Kafenizin espresso çekirdekleriyle özel 'Kafe İmza Kokusu' (kahve + vanilya + sedir) notası sunun",
                "Katılımcıların mumlarına kendi isimlerini verdiği mini kraft etiket & kurdele hediye istasyonu kurun",
            ],
            suggested_day_time="Persembe 19:00 - 21:00",
            cafe_pairing="Bitki cayi veya baharatli chai latte + ev yapimi bademli kurabiye dahil",
            materials_list=[
                "%100 dogal soya mumu (kisi basi 250g) ve pamuk/ahsap fitiller",
                "El yapimi mat seramik veya kehribar cam mum kaplari",
                "Esansiyel koku barı (incir, sedir, bergamot, vanilya, kavrulmus kahve)",
                "Kurutulmus portakal, lavanta, okaliptus ve mum termometresi",
                "Kisisellestirilebilir kraft etiket ve kaligrafi kalemleri",
            ],
            experience_highlights=[
                "Koku piramidi (ust-orta-alt nota) egitimi ile kendi imza karisimini olusturma",
                "Kendi etiketini tasarladigin 1 adet 220ml dogal soya mumu",
                "Aksam isiklarinda muzik ve sicak icecek esliginde aromaterapi atmosferi",
            ],
            instructor_brief="Ilk 20 dk koku notalari tadimi, 40 dk mum eritme/derece kontrolu ve esans harmanlama, 30 dk dokum ve botanik susleme, son 30 dk donma suresinde etiket tasarimi ve sohbet.",
        ),
        WorkshopProposal(
            title="Linol Baski: Kendi Bez Cantani & Posterini Bas",
            subtitle="Kendi motifini oy, murekkebi rulo ile cek ve tek kopya baskini eve gotur.",
            category="Linol Baski",
            trend_score=89,
            why_now="El baskisi tekstil ve analog grafik sanatlar ozellikle Z ve Y kusaginda patlama yapiyor; baski kaldirma ani Reels icin viral gorsel uretiyor.",
            target_audience="Tasarim ogrencileri, ilustrasyon meraklilari, hafta sonu yaratici hobi arayanlar",
            duration_minutes=150,
            capacity_min=6,
            capacity_max=10,
            suggested_price_try=1250,
            suggested_day_time="Pazar 13:30 - 16:00",
            cafe_pairing="Cold brew veya cortado + gunun taze keki dahil",
            materials_list=[
                "A5 yumusak linolyum oyma bloklari ve V/U linol oyma bicak setleri",
                "Su bazli kumas ve kagit baski murekkepleri (terracotta, siyah, adacayi yesili)",
                "Kauçuk baski merdaneleri (brayer) ve murekkep tablalari",
                "Ham pamuk bez canta + 2 adet 300gr dokulu sanat kagidi",
                "Karbon transfer kagidi ve ilham sablon kartlari",
            ],
            experience_highlights=[
                "Cizim bilmeden bile hazir ilham sablonlariyla ozgun kalip oyma",
                "1 adet el baskisi bez canta + 2 adet imzali A5 sanat posteri + kendi kalibin",
                "Kafedeki sanatseverlerle uretim dolu pazar ogleden sonrasi",
            ],
            instructor_brief="20 dk guvenli oyma teknigi ve eskiz aktarimi, 60 dk kalip oyma, 50 dk kagit ve bez cantaya baski alma, son 20 dk kurutma ve toplu sergi fotografi.",
        ),
        WorkshopProposal(
            title="Espresso & Suluboya: Kolaj Zine Gecesi",
            subtitle="Vintage kesikler, suluboya ve kahve dokulariyla kendi 8 sayfalik mini sanat dergini yap.",
            category="Kolaj & Zine",
            trend_score=86,
            why_now="Performans kaygisi olmadan uretilen 'junk journaling' ve zine atolyeleri sosyal medyada yeni mindfulness trendi.",
            target_audience="Yazmayi, kolaji ve defter tutmayi sevenler, sakin bir cuma aksami arayanlar",
            duration_minutes=120,
            capacity_min=6,
            capacity_max=14,
            suggested_price_try=980,
            suggested_day_time="Cuma 19:00 - 21:00",
            cafe_pairing="1 adet imza kahve veya sicak cikolata + tuzlu kis dilimi dahil",
            materials_list=[
                "A3 dokulu pamuk kagitlar ve katlama kemikleri",
                "Vintage dergiler, tipografi kupurleri, washi bantlar ve damga seti",
                "Suluboya paletleri, fircalar ve espresso boyama kaplari",
                "Makas, stick yapistirici ve ince uclu cizim kalemleri",
            ],
            experience_highlights=[
                "8 sayfalik tek parca katlamali kisisel sanat zine'i",
                "Kahve ve suluboya ile organik arka plan boyama teknikleri",
                "Sohbet, plak muzigi ve sifir kural ile ozgur uretim ortami",
            ],
            instructor_brief="15 dk zine katlama ve tema secimi, 35 dk kahve/suluboya zemin calismasi, 55 dk kolaj ve tipografi yerlestirme, 15 dk paylasim cemberi.",
        ),
    ]
    if custom_focus:
        base[0].subtitle = f"{custom_focus} ilhamiyla kendi el yapimi sanat eserini kahve esliginde uret."
    return base[: max(1, min(count, len(base)))]


def generate_demo_instagram_package(
    settings: CafeSettings,
    workshop: WorkshopProposal,
) -> InstagramContentPackage:
    handle = settings.instagram_handle or "@atolyekahve"
    caption = (
        f"Bu hafta sonu ekranlara kisa bir mola verip ellerimizi sanata buluyoruz.\n\n"
        f"{workshop.title} ile {settings.cafe_name}'nin gun isigi alan atolye masasinda bulusuyoruz. "
        f"Hic deneyim gerekmiyor; tum malzemeler, rehberlik ve {workshop.cafe_pairing.lower()} bizden.\n\n"
        f"• Tarih: {workshop.suggested_day_time}\n"
        f"• Kontenjan: {workshop.capacity_max} kisi ile sinirli\n"
        f"• Katilim: {workshop.suggested_price_try} TL (tum malzemeler + ikram dahil)\n\n"
        f"Yerini ayirtmak veya arkadasini etiketlemek icin bize DM'den 'ATOLYE' yazabilirsin. "
        f"Masada gorusmek uzere! ({handle})"
    )
    return InstagramContentPackage(
        hook_line="Hafta sonu ekranlara mola: Kahveni yudumlarken kendi ellerinle uretmeye var misin?",
        caption=caption,
        hashtags=[
            "#istanbulworkshop",
            "#kadikoyatolye",
            "#kafeworkshop",
            "#sanatatolyesi",
            "#elisi",
            "#seramikatolyesi",
            "#haftasonuetkinligi",
            "#kahvevesanat",
            "#yavasyasam",
            "#yaraticietkinlik",
            "#atolyezamani",
            "#butikkafe",
            "#handmadeistanbul",
        ],
        best_posting_time="Sali 19:30 veya Carsamba 12:30 (hafta sonu planlama zamani)",
        carousel_slides=[
            CarouselSlide(
                slide_number=1,
                headline=workshop.title,
                body_text=workshop.subtitle,
                visual_direction="Gun isiginda masa ustu ana kapak fotografi, el yapimi doku ve kahve fincani yan yana.",
            ),
            CarouselSlide(
                slide_number=2,
                headline="Neler Yapacagiz?",
                body_text=workshop.experience_highlights[0],
                visual_direction="Uretim anindan yakin plan eller, malzeme dokulari ve sicak atolye atmosferi.",
            ),
            CarouselSlide(
                slide_number=3,
                headline="Fiyata Neler Dahil?",
                body_text=f"Tum sanat malzemeleri + {workshop.cafe_pairing}.",
                visual_direction="Malzeme flatlay fotografi ve kahve/tatli ikraminin estetik detayi.",
            ),
            CarouselSlide(
                slide_number=4,
                headline="Sinirli Kontenjan!",
                body_text=f"{workshop.suggested_day_time} • Sadece {workshop.capacity_max} kisi. Kayit icin DM!",
                visual_direction="Temiz krem zemin uzerinde tarih/saat ozeti ve sicak davet CTA karti.",
            ),
        ],
        story_sequence=[
            StoryFrame(
                frame_number=1,
                interactive_element="Anket Cikartmasi: 'Hafta sonu ne uretelim?' (Ben varim! / Arkadasimi da kapip geliyorum)",
                copy_text=f"Yeni atolye acildi! {workshop.title} icin masa hazirlaniyor.",
                visual_note="Atolye masasina gun isigi vururken 4 saniyelik yavas kamera kaydirma videosu.",
            ),
            StoryFrame(
                frame_number=2,
                interactive_element="Soru / Detay Kutusu veya Bilgi Kartı",
                copy_text=f"Deneyim gerekmiyor. {workshop.cafe_pairing} bizden, keyifli 2.5 saat senden!",
                visual_note="Malzemeler ve hazirlanan kahvenin arka arkaya hizli 3 kesit fotografi.",
            ),
            StoryFrame(
                frame_number=3,
                interactive_element="Geri Sayim + DM / Link Cikartmasi ('Yerini Ayirt')",
                copy_text=f"{workshop.suggested_day_time} • Son kontenjanlar icin DM'den 'ATOLYE' yaz!",
                visual_note="9:16 dikey estetik atolye afisi (ust ve alt bosluk cikartmalar icin acik).",
            ),
        ],
        reels_idea=ReelsIdea(
            hook_0_3s="Ellerin malzemeye ilk dokundugu an + yaninda taze dokulen latte art (ekran yazisi: 'Sehirde 2 saatlik terapi')",
            shot_list=[
                "0-3 sn: Kahve dokulurken yaninda atolye malzemelerinin hazirlanisi (ASMR ses)",
                "3-7 sn: Katilimcilarin uretim anindan yakin plan el hareketleri",
                "7-12 sn: Gulumsenen sohbet ani ve masadaki renkli malzemeler",
                "12-17 sn: Bitmis eserin gun isiginda final gosterimi + tarih/CTA ekrani",
            ],
            audio_vibe="Yumusak akustik indie / lo-fi caz + dogal atolye ASMR sesleri (finca, firca, kagit)",
            on_screen_text=[
                "Bu hafta sonu planin hazir mi?",
                workshop.title,
                f"Tum malzemeler + kahve dahil ({workshop.suggested_day_time})",
                "Kayit icin DM'den 'ATOLYE' yaz!",
            ],
        ),
        feed_image_prompt=(
            f"Editorial lifestyle photograph for an artisan cafe art workshop titled '{workshop.title}' "
            f"in {settings.city_district}. Warm morning sunlight casting soft botanical shadows across a natural linen "
            f"and wooden table filled with handmade {workshop.category} craft tools, tactile textures, and a ceramic cup "
            f"of specialty latte art. Color palette: {settings.brand_palette}. Kinfolk and Cereal magazine aesthetic, "
            f"shallow depth of field, shot on 35mm film, warm inviting atmosphere, no text or watermarks."
        ),
        story_image_prompt=(
            f"Vertical 9:16 aesthetic lifestyle photograph for an Instagram Story about a {workshop.category} workshop "
            f"at an artisan specialty coffee shop. Clean minimalist warm linen negative space in the upper third and "
            f"lower quarter for stickers, centerpiece showing handmade craft materials and specialty coffee in soft "
            f"golden window light. Palette: {settings.brand_palette}. Editorial film grain, zero embedded text."
        ),
    )

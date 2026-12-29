"""Pydantic schemas for Gemini structured outputs and API contracts."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Gemini Structured Output Schemas (keep JSON schema clean and flat-friendly)
# ---------------------------------------------------------------------------


class TrendItem(BaseModel):
    name: str = Field(description="Trendin kisa ve akilda kalici adi")
    category: str = Field(description="Sanat/tasarim kategorisi (or. Seramik, Mum, Linol Baski, Resim, Kolaj)")
    momentum: str = Field(description="Yukselis durumu: Yukseliste, Viral, veya Mevsimsel Firsat")
    summary: str = Field(description="Bu trendin neden populer oldugu ve kafede nasil uygulanabilecegi (2-3 cumle)")
    visual_aesthetic: str = Field(description="Instagram'da one cikan gorsel estetik ve atmosfer tarifi")


class TrendReportStructured(BaseModel):
    week_theme: str = Field(description="Bu haftanin ana yaratici tema basligi")
    executive_summary: str = Field(description="Kafe yoneticisi icin 3-4 cumlelik haftalik trend ozeti")
    seasonal_hook: str = Field(description="Mevsim, ay veya yaklasan ozel gunlerle baglantili firsat notu")
    viral_instagram_formats: list[str] = Field(
        description="Instagram'da su an yuksek etkilesim alan 3-4 icerik formati (or. POV workshop reels, masa ustu flatlay carousel)"
    )
    top_trends: list[TrendItem] = Field(description="En guclu 4-5 sanat ve tasarim workshop trendi")


class WorkshopProposal(BaseModel):
    title: str = Field(description="Workshop icin cekici, modern ve ozgun Turkce baslik")
    subtitle: str = Field(description="1 cumlelik kisa alt baslik / vaat")
    category: str = Field(description="Ana kategori: Seramik, Mum Yapimi, Linol Baski, Resim & Tuval, Kolaj & Zine, veya Karma Sanat")
    trend_score: int = Field(description="1 ile 100 arasi trend ve ilgi cekicilik puani")
    why_now: str = Field(description="Bu workshop'un tam da bu hafta/donemde neden tutacagi")
    target_audience: str = Field(description="Hedef katilimci profili")
    duration_minutes: int = Field(description="Tahmini sure (dakika, or. 120 veya 150)")
    capacity_min: int = Field(description="Minimum katilimci sayisi")
    capacity_max: int = Field(description="Maksimum katilimci sayisi")
    suggested_price_try: int = Field(description="Kisi basi onerilen katilim ucreti (TL)")
    local_price_range_try: str = Field(
        default="",
        description="Bulunulan ilce/semtteki benzer atolyelerin gozlemlenen fiyat araligi (or. '1.050 - 1.550 TL')",
    )
    pricing_rationale: str = Field(
        default="",
        description="Bu fiyatin bolge ortalamasi, malzeme maliyeti ve ikram dahil neden mantikli oldugu (2 cumle)",
    )
    duo_ticket_price_try: Optional[int] = Field(
        default=None,
        description="Opsiyonel 'Arkadasinla Gel' 2 kisilik indirimli bilet fiyati (TL)",
    )
    creative_twists: list[str] = Field(
        default_factory=list,
        description="Kullanicinin fikrini gelistiren 2-3 yaratici dokunus / alternatif konsept onerisi",
    )
    suggested_day_time: str = Field(description="Onerilen gun ve saat dilimi (or. Cumartesi 14:00 - 16:30)")
    cafe_pairing: str = Field(description="Kafeden fiyata dahil edilecek ozel icecek/tatli eslesmesi")
    materials_list: list[str] = Field(description="Gerekli malzeme ve ekipman listesi")
    experience_highlights: list[str] = Field(description="Katilimcinin eve goturecegi eser ve yasayacagi 3 deneyim unsuru")
    instructor_brief: str = Field(description="Egitmen veya atolye kolaylastiricisi icin kisa akis notu")


class MaterialUsageGuide(BaseModel):
    name: str = Field(description="Malzeme adi")
    quantity_per_person: str = Field(description="Kisi basi veya masa basi miktar (or. '500 gr/kisi', '2 kiside 1 adet')")
    how_to_use: str = Field(description="Bu malzemenin tam olarak nasil hazirlanip kullanilacagi (2-3 net cumle)")
    pro_tip_or_safety: str = Field(description="Kritik puf noktasi, guvenlik veya temizlik notu")


class WorkshopStepGuide(BaseModel):
    step_number: int = Field(description="Asama sirasi (1, 2, 3...)")
    title: str = Field(description="Asama basligi")
    duration_minutes: int = Field(description="Bu asamanin tahmini suresi (dakika)")
    instructions: str = Field(description="Adim adim uygulamanin anlasilir ve detayli anlatimi")
    facilitator_tip: str = Field(description="Egitmenin/kolaylastiricinin bu asamada dikkat edecegi puf noktasi")


class WorkshopTechnicalGuide(BaseModel):
    overview: str = Field(description="Atolyenin teknik akisi ve zorluk seviyesi ozeti (2 cumle)")
    prep_before_workshop: list[str] = Field(description="Atolyeden 30-60 dk once masada yapilacak hazirlik adimlari")
    detailed_materials: list[MaterialUsageGuide] = Field(description="Her malzemenin kullanim ve puf noktasi rehberi")
    step_by_step_guide: list[WorkshopStepGuide] = Field(description="Sifirdan bitise adim adim yapim asamalari")
    common_mistakes: list[str] = Field(description="Katilimcilarin en sik yaptigi hatalar ve aninda kurtarma cozumleri")
    cleanup_and_aftercare: str = Field(description="Atolye sonu temizlik, kurutma/firinlama ve katilimciya bakim notu")


class WorkshopProposalBatch(BaseModel):
    proposals: list[WorkshopProposal] = Field(description="Haftalik onerilen sanat/tasarim workshop listesi")


class CarouselSlide(BaseModel):
    slide_number: int = Field(description="Slayt numarasi (1, 2, 3, 4)")
    headline: str = Field(description="Slayt ust basligi (kisa ve vurucu)")
    body_text: str = Field(description="Slayt kisa metni (1-2 cumle)")
    visual_direction: str = Field(description="Bu slaytta gorunmesi gereken sahne/fotograf notu")


class StoryFrame(BaseModel):
    frame_number: int = Field(description="Story sirasi (1, 2, 3)")
    interactive_element: str = Field(description="Anket, soru kutusu, geri sayim veya link cikartmasi onerisi")
    copy_text: str = Field(description="Story uzerinde yazacak kisa Turkce metin")
    visual_note: str = Field(description="Arka plan video veya fotograf fikri")


class ReelsIdea(BaseModel):
    hook_0_3s: str = Field(description="Ilk 3 saniye izleyiciyi durduran acilis goruntusu ve yazisi")
    shot_list: list[str] = Field(description="3-5 kisa cekim plani adimi")
    audio_vibe: str = Field(description="Muzik veya ASMR ses atmosferi onerisi")
    on_screen_text: list[str] = Field(description="Video boyunca ekranda gorunecek kisa metinler")


class InstagramContentPackage(BaseModel):
    hook_line: str = Field(description="Instagram aciklamasinin ilk cumlesi (dikkat cekici kanca)")
    caption: str = Field(description="Samimi, editoryal, akici Turkce Instagram post aciklamasi (CTA dahil)")
    hashtags: list[str] = Field(description="12-18 adet ilgili Turkce ve nis sanat/kafe hashtag'i (# ile baslayan)")
    best_posting_time: str = Field(description="Onerilen paylasim gun ve saati")
    carousel_slides: list[CarouselSlide] = Field(description="4 slaytlik Instagram carousel plani")
    story_sequence: list[StoryFrame] = Field(description="3 karelik etkilesimli Instagram Story akisi")
    reels_idea: ReelsIdea = Field(description="15-20 saniyelik Reels cekim fikri")
    feed_image_prompt: str = Field(
        description=(
            "Detailed English prompt for an editorial 4:5 Instagram photograph / visual for this workshop "
            "in a sunlit artisan specialty coffee shop & art studio. Specify lighting, tactile craft props, "
            "color palette, composition, and explicitly avoid random garbled text."
        )
    )
    story_image_prompt: str = Field(
        description=(
            "Detailed English prompt for a vertical 9:16 Instagram Story aesthetic visual with clean negative space "
            "at the top and bottom for Instagram stickers, warm cafe-atelier light, no embedded text."
        )
    )


# ---------------------------------------------------------------------------
# Application & API Request/Response Models
# ---------------------------------------------------------------------------


class CafeSettings(BaseModel):
    cafe_name: str = "Atolye Kahve & Sanat"
    city_district: str = "Istanbul, Kadikoy / Moda"
    brand_tone: str = "Samimi, estetik, ilham verici, yavas yasam ve el emegi odakli"
    brand_palette: str = "Krem keten, pismis toprak (terracotta), sicak kahve, adacayi yesili"
    target_audience: str = "22-40 yas arasi yaratici sehirli kitle, tasarim meraklilari, hafta sonu farkli deneyim arayanlar"
    workshop_categories: list[str] = Field(
        default_factory=lambda: [
            "Seramik & El Sekillendirme",
            "Soya Mumu & Koku Tasarimi",
            "Linol Baski & Tshirt/Canta Baskisi",
            "Akrilik / Suluboya & Kahve",
            "Kolaj, Zine & Defter Tasarimi",
        ]
    )
    instagram_handle: str = "@mongel"
    booking_url: str = ""
    price_band_try: str = "950 - 1650 TL"
    workshops_per_week: int = 3
    generate_story_visuals: bool = True
    schedule_enabled: bool = False
    schedule_day: Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"] = "mon"
    schedule_hour: int = 9
    schedule_minute: int = 0
    text_model: str = "gemini-helium"
    image_model: str = "gemini-nano-banana-2.1"
    image_size: Literal["1K", "2K"] = "2K"
    gemini_api_key: str = ""
    updated_at: Optional[str] = None


class CafeSettingsUpdate(BaseModel):
    cafe_name: Optional[str] = None
    city_district: Optional[str] = None
    brand_tone: Optional[str] = None
    brand_palette: Optional[str] = None
    target_audience: Optional[str] = None
    workshop_categories: Optional[list[str]] = None
    instagram_handle: Optional[str] = None
    booking_url: Optional[str] = None
    price_band_try: Optional[str] = None
    workshops_per_week: Optional[int] = None
    generate_story_visuals: Optional[bool] = None
    schedule_enabled: Optional[bool] = None
    schedule_day: Optional[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]] = None
    schedule_hour: Optional[int] = None
    schedule_minute: Optional[int] = None
    text_model: Optional[str] = None
    image_model: Optional[str] = None
    image_size: Optional[Literal["1K", "2K"]] = None
    gemini_api_key: Optional[str] = None


class RunCycleRequest(BaseModel):
    custom_focus: Optional[str] = None
    city_district: Optional[str] = None
    workshop_count: Optional[int] = None
    generate_story_visuals: Optional[bool] = None
    force_demo: bool = False


class WorkshopBriefRequest(BaseModel):
    city_district: str = ""
    workshop_count: int = 2
    user_brief: str
    generate_story_visuals: bool = True


class AssetUpdateRequest(BaseModel):
    name: Optional[str] = None
    category: Optional[Literal["logo", "inspiration", "cafe_photo", "poster_ref"]] = None
    mood_tags: Optional[list[str]] = None
    user_notes: Optional[str] = None
    is_active: Optional[bool] = None


class WorkshopFinanceUpdate(BaseModel):
    material_cost_per_person_try: int = 250
    cafe_pairing_cost_per_person_try: int = 130
    instructor_fee_total_try: int = 2500
    instructor_share_pct: float = 0.0
    other_fixed_cost_try: int = 350


class DesignBuildRequest(BaseModel):
    logo_asset_id: Optional[int] = None
    booking_url: Optional[str] = None


class MonthlyCalendarRequest(BaseModel):
    title: str = "Mongel Aylık Atölye Takvimi"
    subtitle: str = "Kahveni yudumlarken üretmeye var mısın?"
    package_ids: list[int]
    logo_asset_id: Optional[int] = None
    booking_url: Optional[str] = None


class LogoOverlayRequest(BaseModel):
    asset_id: int
    variant: Literal["feed", "story"] = "feed"
    position: Literal["top-left", "top-right", "top-center", "bottom-left", "bottom-right", "bottom-center"] = "bottom-right"
    scale_pct: int = 20
    opacity_pct: int = 95


class PackageUpdateRequest(BaseModel):
    status: Optional[Literal["pending_review", "approved", "revision_requested", "published", "archived"]] = None
    workshop_title: Optional[str] = None
    suggested_day_time: Optional[str] = None
    suggested_price_try: Optional[int] = None
    hook_line: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[list[str]] = None
    best_posting_time: Optional[str] = None
    feed_image_prompt: Optional[str] = None
    story_image_prompt: Optional[str] = None
    reviewer_notes: Optional[str] = None
    scheduled_publish_at: Optional[str] = None


class RegenerateCopyRequest(BaseModel):
    feedback: str = Field(description="Metin revizyonu icin kullanici yonlendirmesi")


class RegenerateVisualRequest(BaseModel):
    variant: Literal["feed", "story"] = "feed"
    prompt_override: Optional[str] = None
    feedback: Optional[str] = None
    logo_asset_id: Optional[int] = None


class GenerateGuideRequest(BaseModel):
    extra_notes: str = ""


class Citation(BaseModel):
    title: str
    url: str


class AgentLogEntry(BaseModel):
    timestamp: str
    agent: str
    stage: str
    status: str
    message: str


class PipelineRunSummary(BaseModel):
    id: int
    trigger_type: str
    custom_focus: str
    mode: str
    status: str
    current_stage: str
    progress_pct: int
    trend_report: Optional[dict[str, Any]] = None
    citations: list[dict[str, str]] = Field(default_factory=list)
    logs: list[dict[str, Any]] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None
    package_count: int = 0

"""4-Agent Autonomous Orchestrator for Cafe Workshop Curation & Instagram Production."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Optional

from app.agents.demo_engine import (
    generate_demo_instagram_package,
    generate_demo_trend_report,
    generate_demo_workshops,
    render_editorial_poster,
)
from app.agents.gemini_client import GeminiStudioClient, resolve_api_key
from app.database import (
    append_run_log,
    create_pipeline_run,
    create_workshop_package,
    get_settings,
    get_workshop_package,
    update_pipeline_run,
    update_workshop_package,
)
from app.schemas import (
    CafeSettings,
    InstagramContentPackage,
    TrendReportStructured,
    WorkshopProposal,
    WorkshopProposalBatch,
)


def _brand_context(settings: CafeSettings) -> str:
    cats = ", ".join(settings.workshop_categories)
    return (
        f"Kafe Adi: {settings.cafe_name}\n"
        f"Konum: {settings.city_district}\n"
        f"Instagram: {settings.instagram_handle}\n"
        f"Marka Dili: {settings.brand_tone}\n"
        f"Renk Paleti & Estetik: {settings.brand_palette}\n"
        f"Hedef Kitle: {settings.target_audience}\n"
        f"Odak Sanat & Tasarim Atolyeleri: {cats}\n"
        f"Fiyat Bandi: {settings.price_band_try}"
    )


class AutonomousWorkshopTeam:
    """Coordinates the 4 specialized agents end-to-end."""

    def __init__(self) -> None:
        self._active_lock = asyncio.Lock()

    def is_running(self) -> bool:
        return self._active_lock.locked()

    async def start_cycle(
        self,
        *,
        trigger_type: str = "manual",
        custom_focus: str = "",
        city_district_override: Optional[str] = None,
        workshop_count: Optional[int] = None,
        generate_story_visuals: Optional[bool] = None,
        force_demo: bool = False,
    ) -> int:
        """Create a run record and launch the 4-agent team asynchronously."""
        settings = get_settings()
        if city_district_override and city_district_override.strip():
            settings = settings.model_copy(update={"city_district": city_district_override.strip()})
        api_key = resolve_api_key(settings)
        use_demo = force_demo or not bool(api_key)
        mode = "demo" if use_demo else "live"

        run_id = create_pipeline_run(
            trigger_type=trigger_type,
            custom_focus=custom_focus.strip(),
            mode=mode,
        )
        asyncio.create_task(
            self._execute_cycle(
                run_id=run_id,
                settings=settings,
                api_key=api_key,
                use_demo=use_demo,
                custom_focus=custom_focus.strip(),
                workshop_count=workshop_count or settings.workshops_per_week,
                generate_story_visuals=(
                    settings.generate_story_visuals
                    if generate_story_visuals is None
                    else generate_story_visuals
                ),
            )
        )
        return run_id

    async def run_cycle_sync(
        self,
        *,
        trigger_type: str = "manual",
        custom_focus: str = "",
        workshop_count: Optional[int] = None,
        generate_story_visuals: Optional[bool] = None,
        force_demo: bool = False,
    ) -> int:
        """Run the full cycle inline and wait for completion (useful for scheduler/tests)."""
        settings = get_settings()
        api_key = resolve_api_key(settings)
        use_demo = force_demo or not bool(api_key)
        mode = "demo" if use_demo else "live"
        run_id = create_pipeline_run(
            trigger_type=trigger_type,
            custom_focus=custom_focus.strip(),
            mode=mode,
        )
        await self._execute_cycle(
            run_id=run_id,
            settings=settings,
            api_key=api_key,
            use_demo=use_demo,
            custom_focus=custom_focus.strip(),
            workshop_count=workshop_count or settings.workshops_per_week,
            generate_story_visuals=(
                settings.generate_story_visuals
                if generate_story_visuals is None
                else generate_story_visuals
            ),
        )
        return run_id

    async def _execute_cycle(
        self,
        *,
        run_id: int,
        settings: CafeSettings,
        api_key: str,
        use_demo: bool,
        custom_focus: str,
        workshop_count: int,
        generate_story_visuals: bool,
    ) -> None:
        async with self._active_lock:
            try:
                await asyncio.to_thread(
                    self._run_pipeline_blocking,
                    run_id=run_id,
                    settings=settings,
                    api_key=api_key,
                    use_demo=use_demo,
                    custom_focus=custom_focus,
                    workshop_count=max(1, min(workshop_count, 5)),
                    generate_story_visuals=generate_story_visuals,
                )
            except Exception as exc:
                append_run_log(
                    run_id,
                    agent="Orkestrator",
                    stage="failed",
                    status="error",
                    message=f"Dongu beklenmeyen bir hata ile durdu: {exc}",
                )
                update_pipeline_run(
                    run_id,
                    status="failed",
                    current_stage="failed",
                    error_message=str(exc),
                    completed=True,
                )

    def _run_pipeline_blocking(
        self,
        *,
        run_id: int,
        settings: CafeSettings,
        api_key: str,
        use_demo: bool,
        custom_focus: str,
        workshop_count: int,
        generate_story_visuals: bool,
    ) -> None:
        today_str = datetime.now().strftime("%d %B %Y")
        client = (
            None
            if use_demo
            else GeminiStudioClient(
                api_key=api_key,
                text_model=settings.text_model,
                image_model=settings.image_model,
            )
        )

        # ------------------------------------------------------------------
        # AGENT 1: Trend Radari (Live Google Search Grounding)
        # ------------------------------------------------------------------
        append_run_log(
            run_id,
            agent="Trend Radari",
            stage="trend_radar",
            status="running",
            message=(
                "Demo modunda ornek sanat & tasarim workshop trendleri derleniyor..."
                if use_demo
                else f"Google Search ile {settings.city_district} ve global sanat/tasarim kafe workshop trendleri taraniyor..."
            ),
            progress_pct=15,
        )

        if use_demo or client is None:
            trend_report, citations = generate_demo_trend_report(settings, custom_focus)
        else:
            research_text, citations, queries = client.run_grounded_search(
                system_instruction=(
                    "Sen yaratıcı kafeler ve sanat atölyeleri konusunda uzman bir Trend Araştırmacısısın. "
                    "Google Search kullanarak güncel sanat, tasarım, seramik, mum yapımı, linol baskı, resim, "
                    "kolaj ve kafe içi yaratıcı workshop trendlerini araştır. Türkçe, somut ve uygulanabilir notlar çıkar."
                ),
                prompt=(
                    f"Bugunun tarihi: {today_str}.\n"
                    f"Kafe profili:\n{_brand_context(settings)}\n"
                    f"Ek kullanici odagi: {custom_focus or 'Genel haftalik trend taramasi'}\n\n"
                    "Lutfen internette guncel aramalar yaparak:\n"
                    "1) {city} ve yakin cevresindeki kafe/sanat atolyelerinde su an populer olan workshop konseptlerini ve gercek katilim ucretlerini (TL),\n"
                    "2) Kullanicinin verdigi proje/fikri bolge kitlesine gore nasil gelistirip farklilastirabilecegimizi,\n"
                    "3) Instagram'da en cok etkilesim ve kayit alan atolye paylasim formatlarini (Reels, Carousel, Story)\n"
                    "detaylica raporla."
                ).replace("{city}", settings.city_district),
            )
            if queries:
                append_run_log(
                    run_id,
                    agent="Trend Radari",
                    stage="trend_radar",
                    status="info",
                    message=f"Canli web aramalari tamamlandi ({len(queries)} sorgu, {len(citations)} kaynak).",
                    progress_pct=25,
                )
            trend_report = client.run_structured_json(
                system_instruction=(
                    "Verilen arastirma notlarini kafe yoneticisi icin temiz, net, Turkce yapilandirilmis trend raporuna donustur."
                ),
                prompt=f"Arastirma notlari:\n\n{research_text}",
                schema_model=TrendReportStructured,
            )

        update_pipeline_run(
            run_id,
            trend_report=trend_report.model_dump(),
            citations=citations,
            progress_pct=30,
        )
        append_run_log(
            run_id,
            agent="Trend Radari",
            stage="trend_radar",
            status="done",
            message=f"Trend raporu hazir: '{trend_report.week_theme}' ({len(trend_report.top_trends)} ana trend).",
            progress_pct=32,
        )

        # ------------------------------------------------------------------
        # AGENT 2: Workshop Kuratoru (Structured Workshop Design)
        # ------------------------------------------------------------------
        append_run_log(
            run_id,
            agent="Workshop Kuratoru",
            stage="workshop_curator",
            status="running",
            message=f"Trend raporuna gore kafeye ozel {workshop_count} adet sanat/tasarim atolyesi kurgulaniyor...",
            progress_pct=42,
        )

        if use_demo or client is None:
            proposals = generate_demo_workshops(settings, count=workshop_count, custom_focus=custom_focus)
        else:
            batch = client.run_structured_json(
                system_instruction=(
                    "Sen butik bir sanat kafesinin deneyimli Workshop Kuratorusun. "
                    "Amacin hem Instagram'da viral olacak kadar estetik hem de kafede operasyonel olarak "
                    "karli ve kolay uygulanabilir sanat/tasarim atolyeleri tasarlamak. Tum ciktilar dogal, "
                    "akici Turkce olmali."
                ),
                prompt=(
                    f"Kafe profili:\n{_brand_context(settings)}\n\n"
                    f"Haftalik Trend Raporu:\n{trend_report.model_dump_json(indent=2)}\n\n"
                    f"Kafe sahibinin proje / workshop briefi: {custom_focus or 'Genel sanat/tasarim atolyesi'}\n\n"
                    f"Lutfen kullanicinin verdigi fikri gelistirerek, farkli yaratici dokunuslar (creative_twists) ekleyerek "
                    f"ve {settings.city_district} bolgesindeki gercek piyasa fiyatlarina gore fiyatlandirma gerekcesi "
                    f"(local_price_range_try, pricing_rationale, duo_ticket_price_try) cikararak tam {workshop_count} adet "
                    "ozgun sanat/tasarim workshop onerisi uret. Her biri icin malzeme listesi, kafe icecek/tatli eslesmesi ve egitmen akis notu net olsun."
                ),
                schema_model=WorkshopProposalBatch,
            )
            proposals = batch.proposals[:workshop_count]

        append_run_log(
            run_id,
            agent="Workshop Kuratoru",
            stage="workshop_curator",
            status="done",
            message=f"{len(proposals)} workshop konsepti tasarlandi: " + ", ".join(p.title for p in proposals),
            progress_pct=52,
        )

        # ------------------------------------------------------------------
        # AGENT 3 & 4: Instagram Stratejisti + Gorsel Tasarim Yonetmeni
        # ------------------------------------------------------------------
        total = max(1, len(proposals))
        for idx, proposal in enumerate(proposals):
            step_base = 55 + int((idx / total) * 40)
            append_run_log(
                run_id,
                agent="Instagram Stratejisti",
                stage="instagram_strategist",
                status="running",
                message=f"[{idx + 1}/{total}] '{proposal.title}' icin post metni, carousel, story ve reels paketi yaziliyor...",
                progress_pct=step_base,
            )

            if use_demo or client is None:
                ig_pkg = generate_demo_instagram_package(settings, proposal)
            else:
                ig_pkg = client.run_structured_json(
                    system_instruction=(
                        "Sen sanat ve ucuncu nesil kahve markalari icin calisan ust duzey bir Instagram "
                        "Icerik Stratejisti ve Kreatif Metin Yazarisin. Klise yapay zeka ifadelerinden kacin; "
                        "samimi, zarif, editoryal Turkce kullan. Gorsel promptlarini ise Ingilizce, cok net, "
                        "fotografik/editoryal sanat yonetimi diliyle ve rastgele bozuk yazi icermeyecek sekilde yaz."
                    ),
                    prompt=(
                        f"Kafe profili:\n{_brand_context(settings)}\n\n"
                        f"Workshop detaylari:\n{proposal.model_dump_json(indent=2)}\n\n"
                        f"Viral format ipuclari: {', '.join(trend_report.viral_instagram_formats)}\n\n"
                        "Bu workshop icin eksiksiz bir Instagram onay paketi (caption, 4 slayt carousel, "
                        "3 kare etkilesimli story, reels fikri, hashtagler, 4:5 feed ve 9:16 story gorsel promptlari) uret."
                    ),
                    schema_model=InstagramContentPackage,
                )

            append_run_log(
                run_id,
                agent="Gorsel Tasarim Yonetmeni",
                stage="visual_designer",
                status="running",
                message=(
                    f"[{idx + 1}/{total}] '{proposal.title}' icin 4:5 Instagram Feed"
                    + (" ve 9:16 Story" if generate_story_visuals else "")
                    + " gorseli uretiliyor..."
                ),
                progress_pct=min(95, step_base + 8),
            )

            feed_image_url: Optional[str] = None
            story_image_url: Optional[str] = None

            if use_demo or client is None:
                feed_image_url = render_editorial_poster(
                    title=proposal.title,
                    subtitle=proposal.subtitle,
                    category=proposal.category,
                    cafe_name=settings.cafe_name,
                    day_time=proposal.suggested_day_time,
                    pairing=proposal.cafe_pairing,
                    variant="feed",
                    palette_idx=idx,
                )
                if generate_story_visuals:
                    story_image_url = render_editorial_poster(
                        title=proposal.title,
                        subtitle=proposal.subtitle,
                        category=proposal.category,
                        cafe_name=settings.cafe_name,
                        day_time=proposal.suggested_day_time,
                        pairing=proposal.cafe_pairing,
                        variant="story",
                        palette_idx=idx,
                    )
            else:
                try:
                    feed_image_url = client.generate_image(
                        prompt=ig_pkg.feed_image_prompt,
                        aspect_ratio="4:5",
                        image_size=settings.image_size,
                        prefix=f"run{run_id}_feed_{idx + 1}",
                    )
                except Exception as img_err:
                    append_run_log(
                        run_id,
                        agent="Gorsel Tasarim Yonetmeni",
                        stage="visual_designer",
                        status="warning",
                        message=f"Feed gorseli API hatasi verdi ({img_err}); yedek editoryal afis olusturuldu.",
                    )
                    feed_image_url = render_editorial_poster(
                        title=proposal.title,
                        subtitle=proposal.subtitle,
                        category=proposal.category,
                        cafe_name=settings.cafe_name,
                        day_time=proposal.suggested_day_time,
                        pairing=proposal.cafe_pairing,
                        variant="feed",
                        palette_idx=idx,
                        custom_note="Yedek onizleme - Gorseli Yeniden Uret ile tekrar deneyin",
                    )

                if generate_story_visuals:
                    try:
                        story_image_url = client.generate_image(
                            prompt=ig_pkg.story_image_prompt,
                            aspect_ratio="9:16",
                            image_size=settings.image_size,
                            prefix=f"run{run_id}_story_{idx + 1}",
                        )
                    except Exception as story_err:
                        append_run_log(
                            run_id,
                            agent="Gorsel Tasarim Yonetmeni",
                            stage="visual_designer",
                            status="warning",
                            message=f"Story gorseli API hatasi verdi ({story_err}); yedek dikey afis olusturuldu.",
                        )
                        story_image_url = render_editorial_poster(
                            title=proposal.title,
                            subtitle=proposal.subtitle,
                            category=proposal.category,
                            cafe_name=settings.cafe_name,
                            day_time=proposal.suggested_day_time,
                            pairing=proposal.cafe_pairing,
                            variant="story",
                            palette_idx=idx,
                            custom_note="Yedek onizleme - Story gorselini yeniden uretebilirsiniz",
                        )

            create_workshop_package(
                run_id=run_id,
                workshop=proposal.model_dump(),
                instagram=ig_pkg.model_dump(),
                feed_image_url=feed_image_url,
                story_image_url=story_image_url,
            )

        append_run_log(
            run_id,
            agent="Orkestrator",
            stage="completed",
            status="done",
            message=f"Haftalik otonom dongu tamamlandi! {len(proposals)} adet workshop & Instagram paketi onay kuyruguna eklendi.",
            progress_pct=100,
        )
        update_pipeline_run(
            run_id,
            status="completed",
            current_stage="completed",
            progress_pct=100,
            completed=True,
        )

    async def regenerate_copy(self, package_id: int, feedback: str) -> dict[str, Any]:
        """Ask the Instagram Strategist agent to revise copy based on owner feedback."""
        pkg = get_workshop_package(package_id)
        if not pkg:
            raise ValueError("Paket bulunamadi.")
        settings = get_settings()
        api_key = resolve_api_key(settings)

        def _work() -> dict[str, Any]:
            if not api_key:
                updated_ig = dict(pkg["instagram"])
                updated_ig["caption"] = (
                    f"{updated_ig['caption']}\n\n"
                    f"[Revizyon Notu Uygulandi: {feedback.strip()}]"
                )
                return updated_ig

            client = GeminiStudioClient(
                api_key=api_key,
                text_model=settings.text_model,
                image_model=settings.image_model,
            )
            revised = client.run_structured_json(
                system_instruction=(
                    "Sen kafenin Instagram Icerik Stratejistisin. Kafe sahibinin revizyon geri bildirimine gore "
                    "Instagram paketini (caption, hook, carousel, story, reels, gorsel promptlari) guncelle. "
                    "Dogal, akici Turkce kullan."
                ),
                prompt=(
                    f"Kafe profili:\n{_brand_context(settings)}\n\n"
                    f"Workshop:\n{WorkshopProposal.model_validate(pkg['workshop']).model_dump_json(indent=2)}\n\n"
                    f"Mevcut Instagram Paketi:\n{InstagramContentPackage.model_validate(pkg['instagram']).model_dump_json(indent=2)}\n\n"
                    f"Kafe Sahibinin Revizyon Istegi: {feedback}"
                ),
                schema_model=InstagramContentPackage,
            )
            return revised.model_dump()

        new_ig = await asyncio.to_thread(_work)
        updated = update_workshop_package(
            package_id,
            instagram=new_ig,
            status="pending_review",
            reviewer_notes=feedback,
        )
        assert updated is not None
        return updated

    async def regenerate_visual(
        self,
        package_id: int,
        *,
        variant: str = "feed",
        prompt_override: Optional[str] = None,
        feedback: Optional[str] = None,
    ) -> dict[str, Any]:
        """Ask the Visual Creative Director agent to regenerate a 4:5 or 9:16 visual."""
        pkg = get_workshop_package(package_id)
        if not pkg:
            raise ValueError("Paket bulunamadi.")
        settings = get_settings()
        api_key = resolve_api_key(settings)
        ig = dict(pkg["instagram"])
        ws = pkg["workshop"]

        prompt_key = "feed_image_prompt" if variant == "feed" else "story_image_prompt"
        final_prompt = (prompt_override or ig.get(prompt_key) or "").strip()
        if feedback:
            final_prompt = f"{final_prompt}\nArt direction adjustment requested by cafe owner: {feedback.strip()}"
        ig[prompt_key] = final_prompt

        def _work() -> str:
            if not api_key:
                return render_editorial_poster(
                    title=ws["title"],
                    subtitle=ws["subtitle"],
                    category=ws["category"],
                    cafe_name=settings.cafe_name,
                    day_time=ws["suggested_day_time"],
                    pairing=ws["cafe_pairing"],
                    variant=variant,
                    palette_idx=(package_id + len(feedback or "")) % 4,
                    custom_note=f"Revize gorsel: {feedback}" if feedback else "Yeniden uretilen demo afis",
                )
            client = GeminiStudioClient(
                api_key=api_key,
                text_model=settings.text_model,
                image_model=settings.image_model,
            )
            return client.generate_image(
                prompt=final_prompt,
                aspect_ratio="4:5" if variant == "feed" else "9:16",
                image_size=settings.image_size,
                prefix=f"pkg{package_id}_{variant}",
            )

        image_url = await asyncio.to_thread(_work)
        kwargs: dict[str, Any] = {"instagram": ig}
        if variant == "feed":
            kwargs["feed_image_url"] = image_url
        else:
            kwargs["story_image_url"] = image_url
        updated = update_workshop_package(package_id, **kwargs)
        assert updated is not None
        return updated


orchestrator = AutonomousWorkshopTeam()

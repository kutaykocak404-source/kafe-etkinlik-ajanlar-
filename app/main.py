"""FastAPI server for Atelier Workshop Studio — 100% API-less Antigravity Native Edition."""

from __future__ import annotations

import asyncio
import io
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.agents.gemini_client import resolve_api_key
from app.antigravity_bridge import (
    generate_nano_banana_api_visual_for_package,
    ingest_antigravity_payload,
)
from app.antigravity_engine import (
    get_conversation_state,
    is_antigravity_direct_available,
    launch_asset_analysis,
    launch_copy_revision,
    launch_visual_regeneration,
    launch_workshop_guide_generation,
    launch_workshop_run,
)
from app.asset_manager import apply_logo_overlay, convert_and_store_asset
from app.design_studio import (
    generate_cafe_qr_poster_png,
    generate_carousel_slides_png,
    generate_mongel_branded_visual,
    generate_monthly_calendar_posters,
    pick_best_logo_for_workshop,
)
from app.finance import compute_workshop_finance
from app.database import (
    ASSETS_READY_DIR,
    BASE_DIR,
    IMAGES_DIR,
    append_run_log,
    clear_workshop_packages,
    create_brand_asset,
    create_pipeline_run,
    create_workshop_brief,
    delete_brand_asset,
    delete_workshop_package,
    ensure_dirs,
    get_brand_asset,
    get_dashboard_stats,
    get_latest_workshop_brief,
    get_pipeline_run,
    get_settings,
    get_workshop_package,
    init_db,
    list_brand_assets,
    list_pipeline_runs,
    list_workshop_packages,
    save_settings,
    update_brand_asset,
    update_pipeline_run,
    update_workshop_package,
)
from app.exporter import build_package_zip
from app.schemas import (
    AssetUpdateRequest,
    CafeSettingsUpdate,
    DesignBuildRequest,
    GenerateGuideRequest,
    LogoOverlayRequest,
    MonthlyCalendarRequest,
    PackageUpdateRequest,
    RegenerateCopyRequest,
    RegenerateVisualRequest,
    WorkshopBriefRequest,
    WorkshopFinanceUpdate,
)

load_dotenv(BASE_DIR / ".env")
STATIC_DIR = BASE_DIR / "static"


def _mask_settings_payload() -> dict[str, Any]:
    settings = get_settings()
    env_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    saved_key = (settings.gemini_api_key or "").strip()
    active_key = saved_key or env_key
    source = "settings" if saved_key else ("env" if env_key else "none")
    data = settings.model_dump()
    data["gemini_api_key"] = ""
    data["has_api_key"] = bool(active_key)
    data["api_key_source"] = source
    data["api_key_preview"] = (
        f"{active_key[:6]}...{active_key[-4:]}" if len(active_key) > 12 else ("Ayarlı" if active_key else "")
    )
    return data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_dirs()
    init_db()
    yield


app = FastAPI(
    title="Atelier Workshop Studio (Antigravity Native)",
    description="API anahtarsız, tamamen Antigravity üzerinde çalışan isteğe bağlı kafe workshop, bölge fiyatlandırma ve Instagram üretim stüdyosu.",
    version="2.0.0",
    lifespan=lifespan,
)

ensure_dirs()
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/media/images", StaticFiles(directory=str(IMAGES_DIR)), name="media_images")
app.mount("/media/assets", StaticFiles(directory=str(ASSETS_READY_DIR)), name="media_assets")


@app.get("/", include_in_schema=False)
async def serve_dashboard() -> FileResponse:
    index_path: Path = STATIC_DIR / "index.html"
    return FileResponse(index_path)


@app.get("/api/overview")
async def api_overview() -> dict[str, Any]:
    settings = get_settings()
    runs = list_pipeline_runs(limit=10)
    direct = is_antigravity_direct_available()
    running = any(r.get("status") == "running" for r in runs[:3])
    active_logos = list_brand_assets(category="logo", active_only=True)
    main_logo_url = None
    for lg in active_logos:
        if "ana logo" in (lg.get("name") or "").lower() or "ana logo" in " ".join(lg.get("mood_tags") or []).lower():
            main_logo_url = lg.get("ready_url")
            break
    if not main_logo_url and active_logos:
        main_logo_url = active_logos[0].get("ready_url")

    api_key = resolve_api_key(settings)
    return {
        "cafe_name": settings.cafe_name,
        "city_district": settings.city_district,
        "instagram_handle": settings.instagram_handle,
        "main_logo_url": main_logo_url,
        "antigravity_direct": direct,
        "has_api_key": bool(api_key),
        "image_model": settings.image_model,
        "mode": "antigravity",
        "is_running": running,
        "stats": get_dashboard_stats(),
        "assets_count": len(list_brand_assets(active_only=True)),
        "logos_count": len(active_logos),
        "latest_brief": get_latest_workshop_brief(),
        "latest_run": runs[0] if runs else None,
        "recent_runs": runs,
    }


@app.get("/api/settings")
async def api_get_settings() -> dict[str, Any]:
    return _mask_settings_payload()


@app.put("/api/settings")
async def api_update_settings(payload: CafeSettingsUpdate) -> dict[str, Any]:
    current = get_settings()
    updates = payload.model_dump(exclude_none=True)
    if "gemini_api_key" in updates:
        raw_key = updates["gemini_api_key"].strip()
        if raw_key == "__CLEAR__":
            updates["gemini_api_key"] = ""
        elif raw_key == "":
            updates.pop("gemini_api_key")
        else:
            updates["gemini_api_key"] = raw_key
    merged = current.model_copy(update=updates)
    save_settings(merged)
    return {"settings": _mask_settings_payload()}


@app.post("/api/briefs/launch")
async def api_launch_brief(payload: WorkshopBriefRequest) -> dict[str, Any]:
    """Save the owner's brief and trigger a live, 100% API-less Antigravity team run."""
    if not payload.user_brief.strip():
        raise HTTPException(status_code=400, detail="Lütfen aklınızdaki atölye fikrini kısaca yazın.")

    settings = get_settings()
    district = payload.city_district.strip() or settings.city_district
    if district and district != settings.city_district:
        settings = save_settings(settings.model_copy(update={"city_district": district}))

    count = max(1, min(payload.workshop_count, 4))
    brief = create_workshop_brief(
        city_district=district,
        workshop_count=count,
        user_brief=payload.user_brief,
        generate_story_visuals=payload.generate_story_visuals,
    )

    if not is_antigravity_direct_available():
        return {
            "launched_directly": False,
            "brief": brief,
            "run_id": None,
            "chat_command": f"Paneldeki #{brief['id']} numaralı brief'imi çalıştır ({district}, {count} workshop).",
        }

    run_id = create_pipeline_run(
        trigger_type="antigravity_panel",
        custom_focus=payload.user_brief.strip(),
        mode="antigravity",
    )
    append_run_log(
        run_id,
        agent="Antigravity Ekibi",
        stage="trend_radar",
        status="running",
        message=f"Görev başlatıldı: {district} bölgesi araştırılıyor ve {count} workshop kurgulanıyor...",
        progress_pct=8,
    )

    try:
        conv_id = launch_workshop_run(
            run_id=run_id,
            brief_id=int(brief["id"]),
            cafe_name=settings.cafe_name,
            city_district=district,
            workshop_count=count,
            user_brief=payload.user_brief.strip(),
            generate_story_visuals=payload.generate_story_visuals,
        )
        update_pipeline_run(run_id, conversation_id=conv_id)
    except Exception as exc:
        update_pipeline_run(
            run_id,
            status="failed",
            current_stage="failed",
            error_message=str(exc),
            completed=True,
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "launched_directly": True,
        "brief": brief,
        "run_id": run_id,
        "conversation_id": conv_id,
    }


@app.get("/api/briefs/latest")
async def api_get_latest_brief() -> dict[str, Any]:
    return {"brief": get_latest_workshop_brief()}


@app.get("/api/conversations/{conversation_id}/status")
async def api_conversation_status(conversation_id: str) -> dict[str, Any]:
    """Return live Antigravity conversation runState so UI polling stops promptly on failure/completion."""
    return {"conversation_id": conversation_id, "run_state": get_conversation_state(conversation_id)}


@app.get("/api/runs")
async def api_list_runs(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    return {"runs": list_pipeline_runs(limit=limit)}


@app.get("/api/runs/{run_id}")
async def api_get_run(run_id: int) -> dict[str, Any]:
    run = get_pipeline_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Çalıştırma kaydı bulunamadı.")
    conv_state = None
    if run.get("status") == "running" and run.get("conversation_id"):
        conv_state = get_conversation_state(run["conversation_id"])
    packages = list_workshop_packages(run_id=run_id)
    return {"run": run, "conversation_state": conv_state, "packages": packages}


def _enrich_package(pkg: dict[str, Any]) -> dict[str, Any]:
    out = dict(pkg)
    out["finance_summary"] = compute_workshop_finance(pkg["workshop"], pkg.get("finance"))
    return out


@app.get("/api/packages")
async def api_list_packages(
    status: str = Query(default="all"),
    run_id: Optional[int] = Query(default=None),
) -> dict[str, Any]:
    pkgs = [_enrich_package(p) for p in list_workshop_packages(status=status, run_id=run_id)]
    return {
        "packages": pkgs,
        "stats": get_dashboard_stats(),
    }


@app.get("/api/packages/{package_id}")
async def api_get_package(package_id: int) -> dict[str, Any]:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    return {"package": _enrich_package(pkg)}


@app.patch("/api/packages/{package_id}")
async def api_update_package(package_id: int, payload: PackageUpdateRequest) -> dict[str, Any]:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")

    ws = dict(pkg["workshop"])
    ig = dict(pkg["instagram"])

    if payload.workshop_title is not None:
        ws["title"] = payload.workshop_title
    if payload.suggested_day_time is not None:
        ws["suggested_day_time"] = payload.suggested_day_time
    if payload.suggested_price_try is not None:
        ws["suggested_price_try"] = payload.suggested_price_try

    if payload.hook_line is not None:
        ig["hook_line"] = payload.hook_line
    if payload.caption is not None:
        ig["caption"] = payload.caption
    if payload.hashtags is not None:
        ig["hashtags"] = payload.hashtags
    if payload.best_posting_time is not None:
        ig["best_posting_time"] = payload.best_posting_time
    if payload.feed_image_prompt is not None:
        ig["feed_image_prompt"] = payload.feed_image_prompt
    if payload.story_image_prompt is not None:
        ig["story_image_prompt"] = payload.story_image_prompt

    updated = update_workshop_package(
        package_id,
        status=payload.status,
        workshop=ws,
        instagram=ig,
        reviewer_notes=payload.reviewer_notes,
        scheduled_publish_at=payload.scheduled_publish_at,
    )
    return {"package": _enrich_package(updated), "stats": get_dashboard_stats()}


@app.put("/api/packages/{package_id}/finance")
async def api_update_package_finance(package_id: int, payload: WorkshopFinanceUpdate) -> dict[str, Any]:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    updated = update_workshop_package(package_id, finance=payload.model_dump())
    assert updated is not None
    return {"package": _enrich_package(updated)}


def _pick_logo_for_design(ws: dict[str, Any], logo_asset_id: Optional[int]) -> Optional[dict[str, Any]]:
    if logo_asset_id is not None:
        return get_brand_asset(logo_asset_id)
    logos = list_brand_assets(category="logo", active_only=True)
    return pick_best_logo_for_workshop(
        category=ws.get("category", ""),
        title=ws.get("title", ""),
        logos=logos,
    )


@app.post("/api/packages/{package_id}/build-carousel")
async def api_build_carousel(package_id: int, payload: DesignBuildRequest) -> dict[str, Any]:
    """Generate 4 ready-to-post 1080x1350 Instagram Carousel PNG slides with auto-matched Mongel logo."""
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    settings = get_settings().model_dump()
    logos = list_brand_assets(category="logo", active_only=True)
    logo = _pick_logo_for_design(pkg["workshop"], payload.logo_asset_id)
    urls = generate_carousel_slides_png(pkg=pkg, settings=settings, logo_asset=logo, all_logos=logos)
    updated = update_workshop_package(package_id, carousel_urls=urls)
    assert updated is not None
    return {
        "package": _enrich_package(updated),
        "carousel_urls": urls,
        "matched_logo": logo["name"] if logo else None,
    }


@app.post("/api/packages/{package_id}/build-poster")
async def api_build_qr_poster(package_id: int, payload: DesignBuildRequest) -> dict[str, Any]:
    """Generate a print-ready A4/A5 cafe counter & window poster PNG with scannable QR code."""
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    settings = get_settings().model_dump()
    logos = list_brand_assets(category="logo", active_only=True)
    logo = _pick_logo_for_design(pkg["workshop"], payload.logo_asset_id)
    url = generate_cafe_qr_poster_png(
        pkg=pkg,
        settings=settings,
        logo_asset=logo,
        all_logos=logos,
        booking_url=payload.booking_url,
    )
    updated = update_workshop_package(package_id, poster_image_url=url)
    assert updated is not None
    return {
        "package": _enrich_package(updated),
        "poster_image_url": url,
        "matched_logo": logo["name"] if logo else None,
    }


@app.post("/api/packages/{package_id}/build-branded-visual")
async def api_build_branded_visual(package_id: int, payload: RegenerateVisualRequest) -> dict[str, Any]:
    """Generate an instant quota-free Mongel winged-monkey mascot graphic visual (4:5 Feed or 9:16 Story)."""
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    settings = get_settings().model_dump()
    logos = list_brand_assets(category="logo", active_only=True)
    chosen_logo = get_brand_asset(payload.logo_asset_id) if payload.logo_asset_id is not None else None
    url, matched_name = generate_mongel_branded_visual(
        pkg=pkg,
        settings=settings,
        variant=payload.variant,
        logo_asset=chosen_logo,
        all_logos=logos,
        custom_note=(payload.feedback or "").strip() or None,
    )
    kwargs = {"feed_image_url": url} if payload.variant == "feed" else {"story_image_url": url}
    updated = update_workshop_package(package_id, **kwargs)
    assert updated is not None
    return {
        "package": _enrich_package(updated),
        "image_url": url,
        "matched_mascot": matched_name,
    }


@app.post("/api/packages/{package_id}/generate-api-visual")
async def api_generate_nano_banana_api_visual(package_id: int, payload: RegenerateVisualRequest) -> dict[str, Any]:
    """Generate a real Nano Banana API visual with the matched Mongel mascot PNG as multimodal reference.

    Automatically steps down through Nano Banana models (3 -> 2.1 -> 3.1-flash-lite-image) on quota/tier errors,
    and falls back to the quota-free Mongel mascot graphic visual if all API models are exhausted.
    """
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    settings = get_settings()
    api_key = resolve_api_key(settings)
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="Nano Banana API görsel üretimi için önce Kafe Profili sekmesinden Gemini API anahtarınızı ekleyin.",
        )

    fallback_used = False
    try:
        url, model_used, mascot_name = await asyncio.to_thread(
            generate_nano_banana_api_visual_for_package,
            pkg=pkg,
            settings=settings,
            api_key=api_key,
            variant=payload.variant,
            feedback=(payload.feedback or "").strip(),
            prompt_override=payload.prompt_override,
            logo_asset_id=payload.logo_asset_id,
        )
    except Exception as api_err:
        # Seamless fallback to quota-free Mongel mascot graphic poster
        logos = list_brand_assets(category="logo", active_only=True)
        chosen_logo = get_brand_asset(payload.logo_asset_id) if payload.logo_asset_id is not None else None
        url, mascot_name = generate_mongel_branded_visual(
            pkg=pkg,
            settings=settings.model_dump(),
            variant=payload.variant,
            logo_asset=chosen_logo,
            all_logos=logos,
            custom_note=(payload.feedback or "").strip() or None,
        )
        model_used = "mongel-grafik-yedek"
        fallback_used = True
        update_workshop_package(
            package_id,
            reviewer_notes=f"Nano Banana API hatası ({api_err}) nedeniyle Mongel grafik yedeği oluşturuldu.",
        )

    kwargs = {"feed_image_url": url} if payload.variant == "feed" else {"story_image_url": url}
    updated = update_workshop_package(package_id, **kwargs)
    assert updated is not None
    return {
        "package": _enrich_package(updated),
        "image_url": url,
        "model_used": model_used,
        "matched_mascot": mascot_name,
        "fallback_used": fallback_used,
    }


@app.post("/api/calendar/generate")
async def api_generate_monthly_calendar(payload: MonthlyCalendarRequest) -> dict[str, Any]:
    """Combine selected workshops into a Monthly Instagram Calendar (4:5) & A4 Print QR Poster."""
    selected: list[dict[str, Any]] = []
    for pid in payload.package_ids:
        pkg = get_workshop_package(pid)
        if pkg:
            selected.append(pkg)
    if not selected:
        raise HTTPException(status_code=400, detail="Lütfen takvime eklemek için en az 1 workshop seçin.")

    settings = get_settings().model_dump()
    logo = _pick_logo_for_design({"category": "genel", "title": payload.title}, payload.logo_asset_id)
    result = generate_monthly_calendar_posters(
        title=payload.title.strip() or "Mongel Aylık Atölye Takvimi",
        subtitle=payload.subtitle.strip(),
        packages=selected,
        settings=settings,
        logo_asset=logo,
        booking_url=payload.booking_url,
    )
    return {
        **result,
        "workshop_count": len(selected),
        "matched_logo": logo["name"] if logo else None,
    }


@app.delete("/api/packages")
async def api_clear_packages(status: str = Query(default="all")) -> dict[str, Any]:
    """Bulk-delete packages in the Approval Queue (all or filtered by status)."""
    deleted_count = clear_workshop_packages(status=status)
    return {"deleted_count": deleted_count, "status": status, "stats": get_dashboard_stats()}


@app.delete("/api/packages/{package_id}")
async def api_delete_package(package_id: int) -> dict[str, Any]:
    ok = delete_workshop_package(package_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    return {"deleted": True, "stats": get_dashboard_stats()}


@app.post("/api/packages/{package_id}/regenerate-copy")
async def api_regenerate_copy(package_id: int, payload: RegenerateCopyRequest) -> dict[str, Any]:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    if not is_antigravity_direct_available():
        raise HTTPException(
            status_code=503,
            detail="Doğrudan Antigravity bağlantısı kapalı. Revizyonu Antigravity sohbetinden isteyebilirsiniz.",
        )
    conv_id = launch_copy_revision(package_id=package_id, feedback=payload.feedback.strip())
    return {
        "queued": True,
        "conversation_id": conv_id,
        "previous_updated_at": pkg["updated_at"],
    }


@app.post("/api/packages/{package_id}/regenerate-visual")
async def api_regenerate_visual(package_id: int, payload: RegenerateVisualRequest) -> dict[str, Any]:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    if not is_antigravity_direct_available():
        raise HTTPException(
            status_code=503,
            detail="Doğrudan Antigravity bağlantısı kapalı. Görsel yenilemeyi Antigravity sohbetinden isteyebilirsiniz.",
        )
    conv_id = launch_visual_regeneration(
        package_id=package_id,
        variant=payload.variant,
        feedback=(payload.feedback or "").strip(),
        prompt_override=payload.prompt_override,
    )
    return {
        "queued": True,
        "conversation_id": conv_id,
        "previous_updated_at": pkg["updated_at"],
    }


@app.post("/api/packages/{package_id}/generate-guide")
async def api_generate_workshop_guide(package_id: int, payload: GenerateGuideRequest) -> dict[str, Any]:
    """Trigger Agent 3 (Atölye Teknik Eğitmeni) to build detailed material-usage & step-by-step making guide."""
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    if not is_antigravity_direct_available():
        raise HTTPException(
            status_code=503,
            detail="Doğrudan Antigravity bağlantısı kapalı. Rehberi Antigravity sohbetinden isteyebilirsiniz.",
        )
    conv_id = launch_workshop_guide_generation(
        package_id=package_id,
        extra_notes=(payload.extra_notes or "").strip(),
    )
    return {
        "queued": True,
        "conversation_id": conv_id,
        "previous_updated_at": pkg["updated_at"],
    }


@app.post("/api/packages/{package_id}/apply-logo")
async def api_apply_logo_overlay(package_id: int, payload: LogoOverlayRequest) -> dict[str, Any]:
    """Composite an exact transparent brand logo PNG onto a package's Feed or Story image."""
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    asset = get_brand_asset(payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Logo asset'i bulunamadı.")

    base_url = pkg.get("feed_image_url") if payload.variant == "feed" else pkg.get("story_image_url")
    if not base_url:
        raise HTTPException(status_code=400, detail="Bu oran için henüz görsel bulunmuyor.")

    try:
        new_url = apply_logo_overlay(
            base_media_url=base_url,
            logo_ready_path=asset["ready_path"],
            position=payload.position,
            scale_pct=payload.scale_pct,
            opacity_pct=payload.opacity_pct,
            prefix=f"pkg{package_id}_{payload.variant}_logo{asset['id']}",
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Logo yerleştirilemedi: {exc}") from exc

    kwargs = {"feed_image_url": new_url} if payload.variant == "feed" else {"story_image_url": new_url}
    updated = update_workshop_package(package_id, **kwargs)
    return {"package": _enrich_package(updated), "image_url": new_url}


# ---------------------------------------------------------------------------
# Brand Assets & Inspiration Converter Endpoints (`assets/` directory)
# ---------------------------------------------------------------------------


@app.get("/api/assets")
async def api_list_assets(category: str = Query(default="all")) -> dict[str, Any]:
    return {"assets": list_brand_assets(category=category)}


@app.post("/api/assets/upload")
async def api_upload_assets(
    files: list[UploadFile] = File(...),
    category: str = Form(default="logo"),
    mood_tags: str = Form(default=""),
    user_notes: str = Form(default=""),
    remove_white_bg: bool = Form(default=False),
) -> dict[str, Any]:
    """Upload one or many logos/references in any image/vector format and auto-convert to PNG."""
    if category not in ("logo", "inspiration", "cafe_photo", "poster_ref"):
        category = "logo"

    parsed_tags = [t.strip() for t in mood_tags.split(",") if t.strip()]
    uploaded: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for f in files:
        fname = f.filename or "asset.png"
        try:
            raw = await f.read()
            if not raw:
                raise ValueError("Dosya boş.")
            meta = convert_and_store_asset(
                filename=fname,
                raw_bytes=raw,
                category=category,
                remove_white_bg=remove_white_bg,
            )
            display_name = Path(fname).stem.replace("_", " ").replace("-", " ").strip() or fname
            asset = create_brand_asset(
                name=display_name,
                category=category,
                original_filename=meta["original_filename"],
                original_ext=meta["original_ext"],
                original_path=meta["original_path"],
                ready_path=meta["ready_path"],
                ready_url=meta["ready_url"],
                width=meta["width"],
                height=meta["height"],
                palette=meta["palette"],
                mood_tags=parsed_tags,
                user_notes=user_notes,
                is_active=True,
            )
            uploaded.append(asset)
        except Exception as exc:
            errors.append({"filename": fname, "error": str(exc)})

    if not uploaded and errors:
        raise HTTPException(status_code=400, detail=errors[0]["error"])

    return {"uploaded": uploaded, "errors": errors, "count": len(uploaded)}


@app.patch("/api/assets/{asset_id}")
async def api_update_asset(asset_id: int, payload: AssetUpdateRequest) -> dict[str, Any]:
    if not get_brand_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset bulunamadı.")
    updated = update_brand_asset(
        asset_id,
        name=payload.name,
        category=payload.category,
        mood_tags=payload.mood_tags,
        user_notes=payload.user_notes,
        is_active=payload.is_active,
    )
    return {"asset": updated}


@app.delete("/api/assets/{asset_id}")
async def api_delete_asset(asset_id: int) -> dict[str, Any]:
    if not delete_brand_asset(asset_id):
        raise HTTPException(status_code=404, detail="Asset bulunamadı.")
    return {"deleted": True}


@app.post("/api/assets/{asset_id}/analyze")
async def api_analyze_asset(asset_id: int) -> dict[str, Any]:
    """Ask Antigravity to visually analyze an uploaded reference/logo and produce Mongel ideas."""
    asset = get_brand_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset bulunamadı.")
    if not is_antigravity_direct_available():
        raise HTTPException(
            status_code=503,
            detail="Doğrudan Antigravity bağlantısı kapalı. Sohbetten bu asset'i analiz etmemi isteyebilirsiniz.",
        )
    settings = get_settings()
    conv_id = launch_asset_analysis(
        asset_id=asset_id,
        asset_name=asset["name"],
        asset_category=asset["category"],
        ready_path=asset["ready_path"],
        cafe_name=settings.cafe_name,
        user_notes=asset.get("user_notes", ""),
    )
    return {
        "queued": True,
        "conversation_id": conv_id,
        "previous_updated_at": asset["updated_at"],
    }


@app.post("/api/antigravity/ingest")
async def api_antigravity_ingest(payload: dict[str, Any]) -> dict[str, Any]:
    """Receive a complete workshop & Nano Banana visual cycle produced by Antigravity."""
    try:
        result = ingest_antigravity_payload(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Antigravity verisi aktarılamadı: {exc}") from exc
    return {**result, "stats": get_dashboard_stats()}


@app.get("/api/packages/{package_id}/export")
async def api_export_package(package_id: int) -> StreamingResponse:
    pkg = get_workshop_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Workshop paketi bulunamadı.")
    zip_bytes, filename = build_package_zip(pkg)
    return StreamingResponse(
        io.BytesIO(zip_bytes),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

"""Antigravity Bridge CLI & helpers for 100% API-key-free native integration.

Allows Antigravity agent runs to read cafe settings/briefs, push live progress
updates to the dashboard, complete runs with workshops + Nano Banana visuals,
and apply copy/visual revisions directly into SQLite.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path
from typing import Any

from app.database import (
    IMAGES_DIR,
    append_run_log,
    create_pipeline_run,
    create_workshop_package,
    ensure_dirs,
    get_brand_asset,
    get_latest_workshop_brief,
    get_settings,
    get_workshop_package,
    init_db,
    list_brand_assets,
    mark_brief_completed,
    update_brand_asset,
    update_pipeline_run,
    update_workshop_package,
)
from app.agents.gemini_client import GeminiStudioClient, resolve_api_key
from app.design_studio import generate_mongel_branded_visual, pick_best_logo_for_workshop
from app.schemas import InstagramContentPackage, TrendReportStructured, WorkshopProposal, WorkshopTechnicalGuide


def _copy_generated_image(source_path: str | None, prefix: str) -> str | None:
    if not source_path:
        return None
    src = Path(source_path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"Gorsel dosyasi bulunamadi: {source_path}")
    ensure_dirs()
    ext = src.suffix.lower() if src.suffix else ".png"
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"
    filename = f"agy_{prefix}_{uuid.uuid4().hex[:10]}{ext}"
    dest = IMAGES_DIR / filename
    shutil.copy2(src, dest)
    return f"/media/images/{filename}"


def _persist_packages_for_run(run_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    trend_report = TrendReportStructured.model_validate(payload["trend_report"])
    citations = [
        {"title": str(c.get("title") or c.get("url") or ""), "url": str(c.get("url") or "")}
        for c in (payload.get("citations") or [])
        if c.get("url")
    ]
    items = payload.get("packages") or []
    if not items:
        raise ValueError("En az bir workshop paketi gereklidir.")

    update_pipeline_run(
        run_id,
        trend_report=trend_report.model_dump(),
        citations=citations,
        progress_pct=90,
    )

    created_ids: list[int] = []
    for idx, item in enumerate(items, start=1):
        ws = WorkshopProposal.model_validate(item["workshop"])
        ig = InstagramContentPackage.model_validate(item["instagram"])
        guide_dict = None
        if item.get("guide"):
            guide_dict = WorkshopTechnicalGuide.model_validate(item["guide"]).model_dump()

        feed_url = item.get("feed_image_url")
        if not feed_url and item.get("feed_image_path"):
            feed_url = _copy_generated_image(item["feed_image_path"], f"run{run_id}_feed_{idx}")

        story_url = item.get("story_image_url")
        if not story_url and item.get("story_image_path"):
            story_url = _copy_generated_image(item["story_image_path"], f"run{run_id}_story_{idx}")

        pkg_id = create_workshop_package(
            run_id=run_id,
            workshop=ws.model_dump(),
            instagram=ig.model_dump(),
            feed_image_url=feed_url,
            story_image_url=story_url,
            guide=guide_dict,
        )
        created_ids.append(pkg_id)

    append_run_log(
        run_id,
        agent="Antigravity Ekibi",
        stage="completed",
        status="done",
        message=(
            f"Bölge araştırması, fiyatlandırma ve {len(created_ids)} workshop + Nano Banana görsel paketi "
            "onay kuyruğuna eklendi!"
        ),
        progress_pct=100,
    )
    update_pipeline_run(
        run_id,
        status="completed",
        current_stage="completed",
        progress_pct=100,
        completed=True,
    )
    if payload.get("brief_id"):
        mark_brief_completed(int(payload["brief_id"]))
    return {"run_id": run_id, "package_ids": created_ids, "count": len(created_ids)}


def generate_nano_banana_api_visual_for_package(
    *,
    pkg: dict[str, Any],
    settings: Any,
    api_key: str,
    variant: str = "feed",
    feedback: str = "",
    prompt_override: str | None = None,
    logo_asset_id: int | None = None,
) -> tuple[str, str, str | None]:
    """Generate a real Nano Banana API visual referencing the topic-matched Mongel winged-monkey mascot."""
    ws = pkg["workshop"]
    ig = pkg["instagram"]
    logos = list_brand_assets(category="logo", active_only=True)

    mascot = (
        get_brand_asset(logo_asset_id)
        if logo_asset_id is not None
        else pick_best_logo_for_workshop(
            category=ws.get("category", ""),
            title=ws.get("title", ""),
            logos=logos,
        )
    )

    main_logo = None
    for lg in logos:
        if "ana logo" in (lg.get("name") or "").lower():
            main_logo = lg
            break

    ref_paths: list[str] = []
    if mascot and mascot.get("ready_path"):
        ref_paths.append(mascot["ready_path"])
    if main_logo and main_logo.get("ready_path") and main_logo["ready_path"] not in ref_paths:
        ref_paths.append(main_logo["ready_path"])

    base_prompt = (
        prompt_override
        or (ig.get("feed_image_prompt") if variant == "feed" else ig.get("story_image_prompt"))
        or f"Editorial coffee shop art workshop visual for {ws.get('title', '')}"
    )

    mascot_name = mascot["name"] if mascot else "Mongel winged-monkey mascot"
    ratio = "4:5" if variant == "feed" else "9:16"
    story_hint = (
        "Vertical 9:16 Instagram Story composition with calm, clean cream (#FCFCEF) negative space at the top and bottom for Instagram stickers. "
        if variant == "story"
        else "Editorial 4:5 Instagram Feed portrait composition. "
    )
    feedback_clause = f"\nOwner creative direction (HIGHEST PRIORITY): {feedback.strip()}\n" if feedback and feedback.strip() else ""

    final_prompt = (
        f"{story_hint}"
        f"Brand: {settings.cafe_name} ({settings.city_district}) — official brand palette: {settings.brand_palette}.\n"
        f"Reference images attached: Image 1 is our exact Mongel winged-monkey mascot ('{mascot_name}'), "
        f"and any second image is our Mongel Coffee emblem. Incorporate our exact winged-monkey mascot with halo "
        f"naturally into the scene so it matches the workshop topic ('{ws.get('title', '')}' — {ws.get('category', '')}).\n"
        f"{feedback_clause}"
        f"Scene details: {base_prompt}\n"
        f"Style: Warm boutique coffee shop + creative craft studio editorial aesthetic, crisp lighting, tactile textures, "
        f"zero garbled text, zero watermarks."
    )

    client = GeminiStudioClient(
        api_key=api_key,
        text_model=settings.text_model,
        image_model=settings.image_model,
    )
    url, model_used = client.generate_image(
        prompt=final_prompt,
        aspect_ratio=ratio,
        image_size=settings.image_size,
        prefix=f"nbapi_pkg{pkg['id']}_{variant}",
        reference_paths=ref_paths,
        allow_fallback=True,
    )
    return url, model_used, (mascot["name"] if mascot else None)


def ingest_antigravity_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a new run and persist a complete Antigravity-produced workshop cycle."""
    init_db()
    ensure_dirs()
    run_id = create_pipeline_run(
        trigger_type=payload.get("trigger_type", "antigravity"),
        custom_focus=str(payload.get("custom_focus") or "").strip(),
        mode="antigravity",
    )
    return _persist_packages_for_run(run_id, payload)


def complete_antigravity_run(run_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Finalize an existing running pipeline_run with workshops + Nano Banana visuals."""
    init_db()
    ensure_dirs()
    return _persist_packages_for_run(run_id, payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="Atelier Workshop Studio — Antigravity Bridge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("read-settings", help="Print current cafe settings as JSON")
    sub.add_parser("read-brief", help="Print latest user workshop brief as JSON")

    p_assets = sub.add_parser("list-assets", help="List active brand logos and inspiration assets as JSON")
    p_assets.add_argument("--all", action="store_true", help="Include inactive assets too")

    p_asset_idea = sub.add_parser("save-asset-ideas", help="Save AI idea notes generated from an uploaded asset")
    p_asset_idea.add_argument("--asset-id", type=int, required=True)
    p_asset_idea.add_argument("--file", help="Path to UTF-8 text file with idea notes")
    p_asset_idea.add_argument("--notes", help="Inline idea notes")

    p_pkg = sub.add_parser("read-package", help="Print a workshop package as JSON")
    p_pkg.add_argument("--package-id", type=int, required=True)

    p_prog = sub.add_parser("update-progress", help="Append live agent progress to a running cycle")
    p_prog.add_argument("--run-id", type=int, required=True)
    p_prog.add_argument("--agent", required=True)
    p_prog.add_argument("--stage", required=True)
    p_prog.add_argument("--pct", type=int, required=True)
    p_prog.add_argument("--message", required=True)

    p_comp = sub.add_parser("complete-run", help="Complete an existing run with JSON payload")
    p_comp.add_argument("--run-id", type=int, required=True)
    p_comp.add_argument("--file", required=True)

    p_fail = sub.add_parser("fail-run", help="Mark a run as failed with an error message")
    p_fail.add_argument("--run-id", type=int, required=True)
    p_fail.add_argument("--error", required=True)

    p_ingest = sub.add_parser("ingest", help="Create a new run and ingest a JSON payload")
    p_ingest.add_argument("--file", required=True)

    p_copy = sub.add_parser("update-package-copy", help="Update a package's Instagram copy JSON")
    p_copy.add_argument("--package-id", type=int, required=True)
    p_copy.add_argument("--file", required=True)
    p_copy.add_argument("--notes", default="")

    p_vis = sub.add_parser("update-package-visual", help="Update a package's Feed or Story image")
    p_vis.add_argument("--package-id", type=int, required=True)
    p_vis.add_argument("--variant", choices=["feed", "story"], required=True)
    p_vis.add_argument("--image-path", required=True)

    p_guide = sub.add_parser("update-package-guide", help="Update a package's technical material & step-by-step guide")
    p_guide.add_argument("--package-id", type=int, required=True)
    p_guide.add_argument("--file", required=True)

    p_perr = sub.add_parser("record-package-error", help="Record an error note on a package when async task fails")
    p_perr.add_argument("--package-id", type=int, required=True)
    p_perr.add_argument("--error", required=True)

    p_match = sub.add_parser("match-mascot", help="Pick the best theme-matched Mongel mascot PNG for a workshop")
    p_match.add_argument("--category", required=True)
    p_match.add_argument("--title", required=True)

    p_fb = sub.add_parser("generate-fallback-visual", help="Generate quota-free Mongel mascot graphic visual for a package")
    p_fb.add_argument("--package-id", type=int, required=True)
    p_fb.add_argument("--variant", choices=["feed", "story"], default="feed")
    p_fb.add_argument("--note", default="")

    p_api_v = sub.add_parser("generate-api-visual", help="Generate Nano Banana API visual with Mongel mascot reference")
    p_api_v.add_argument("--package-id", type=int, required=True)
    p_api_v.add_argument("--variant", choices=["feed", "story"], default="feed")
    p_api_v.add_argument("--feedback", default="")
    p_api_v.add_argument("--logo-asset-id", type=int, default=None)

    args = parser.parse_args()
    init_db()

    if args.cmd == "read-settings":
        data = get_settings().model_dump()
        data.pop("gemini_api_key", None)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "read-brief":
        print(json.dumps(get_latest_workshop_brief() or {}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "list-assets":
        assets = list_brand_assets(active_only=not args.all)
        print(json.dumps(assets, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "save-asset-ideas":
        notes_text = args.notes or ""
        if args.file:
            notes_text = Path(args.file).read_text(encoding="utf-8").strip()
        if not get_brand_asset(args.asset_id):
            print(json.dumps({"error": "Asset bulunamadi"}))
            return 1
        updated = update_brand_asset(args.asset_id, ai_idea_notes=notes_text)
        print(json.dumps({"ok": True, "asset": updated}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "read-package":
        pkg = get_workshop_package(args.package_id)
        if not pkg:
            print(json.dumps({"error": "Paket bulunamadi"}))
            return 1
        print(json.dumps(pkg, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "update-progress":
        append_run_log(
            args.run_id,
            agent=args.agent,
            stage=args.stage,
            status="running",
            message=args.message,
            progress_pct=max(0, min(99, args.pct)),
        )
        print(json.dumps({"ok": True, "run_id": args.run_id, "pct": args.pct}))
        return 0

    if args.cmd == "complete-run":
        payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
        res = complete_antigravity_run(args.run_id, payload)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "fail-run":
        append_run_log(
            args.run_id,
            agent="Antigravity Ekibi",
            stage="failed",
            status="error",
            message=args.error,
        )
        update_pipeline_run(
            args.run_id,
            status="failed",
            current_stage="failed",
            error_message=args.error,
            completed=True,
        )
        print(json.dumps({"ok": True, "run_id": args.run_id, "status": "failed"}))
        return 0

    if args.cmd == "ingest":
        payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
        res = ingest_antigravity_payload(payload)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "update-package-copy":
        ig_raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
        ig = InstagramContentPackage.model_validate(ig_raw)
        updated = update_workshop_package(
            args.package_id,
            instagram=ig.model_dump(),
            status="pending_review",
            reviewer_notes=args.notes or "Antigravity tarafından revize edildi",
        )
        if not updated:
            return 1
        print(json.dumps({"ok": True, "package_id": args.package_id}))
        return 0

    if args.cmd == "update-package-visual":
        url = _copy_generated_image(args.image_path, f"pkg{args.package_id}_{args.variant}")
        kwargs = {"feed_image_url": url} if args.variant == "feed" else {"story_image_url": url}
        updated = update_workshop_package(args.package_id, **kwargs)
        if not updated:
            return 1
        print(json.dumps({"ok": True, "package_id": args.package_id, "image_url": url}))
        return 0

    if args.cmd == "update-package-guide":
        guide_raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
        guide = WorkshopTechnicalGuide.model_validate(guide_raw)
        updated = update_workshop_package(args.package_id, guide=guide.model_dump())
        if not updated:
            return 1
        print(json.dumps({"ok": True, "package_id": args.package_id}))
        return 0

    if args.cmd == "record-package-error":
        updated = update_workshop_package(args.package_id, reviewer_notes=f"[HATA] {args.error.strip()}")
        if not updated:
            return 1
        print(json.dumps({"ok": True, "package_id": args.package_id}))
        return 0

    if args.cmd == "match-mascot":
        logos = list_brand_assets(category="logo", active_only=True)
        best = pick_best_logo_for_workshop(category=args.category, title=args.title, logos=logos)
        print(json.dumps(best or {}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "generate-fallback-visual":
        pkg = get_workshop_package(args.package_id)
        if not pkg:
            return 1
        settings = get_settings().model_dump()
        logos = list_brand_assets(category="logo", active_only=True)
        url, matched_name = generate_mongel_branded_visual(
            pkg=pkg,
            settings=settings,
            variant=args.variant,
            all_logos=logos,
            custom_note=args.note.strip() or None,
        )
        kwargs = {"feed_image_url": url} if args.variant == "feed" else {"story_image_url": url}
        note_msg = (
            f"Nano Banana kotası dolduğu için '{matched_name or 'Mongel'}' maskotlu grafik afiş yedeği oluşturuldu."
            if args.note.strip()
            else f"'{matched_name or 'Mongel'}' maskotlu Mongel grafik görseli oluşturuldu."
        )
        update_workshop_package(args.package_id, reviewer_notes=note_msg, **kwargs)
        print(json.dumps({"ok": True, "image_url": url, "matched_mascot": matched_name}, ensure_ascii=False))
        return 0

    if args.cmd == "generate-api-visual":
        pkg = get_workshop_package(args.package_id)
        if not pkg:
            return 1
        settings = get_settings()
        api_key = resolve_api_key(settings)
        if not api_key:
            print(json.dumps({"ok": False, "error": "Gemini API anahtarı ayarlı değil"}))
            return 1
        url, model_used, mascot_name = generate_nano_banana_api_visual_for_package(
            pkg=pkg,
            settings=settings,
            api_key=api_key,
            variant=args.variant,
            feedback=args.feedback,
            logo_asset_id=args.logo_asset_id,
        )
        kwargs = {"feed_image_url": url} if args.variant == "feed" else {"story_image_url": url}
        update_workshop_package(args.package_id, **kwargs)
        print(json.dumps({"ok": True, "image_url": url, "model_used": model_used, "matched_mascot": mascot_name}, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())

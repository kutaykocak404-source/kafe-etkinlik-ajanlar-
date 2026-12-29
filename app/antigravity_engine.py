"""Native Antigravity ConversationService engine (100% API-key-free).

Uses the local Antigravity Language Server address and CSRF token inherited from
the runtime environment (never persisted to disk) to trigger real Antigravity
agent runs on demand from the web dashboard.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

from app.database import BASE_DIR

SKILL_PATH = Path.home() / ".gemini" / "config" / "skills" / "atelier-workshop-team" / "SKILL.md"
PYTHON_EXE = BASE_DIR / ".venv" / "Scripts" / "python.exe"


def _ls_address() -> str:
    return (os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()


def _csrf_token() -> str:
    return (os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()


def _project_id() -> str:
    return (os.environ.get("ANTIGRAVITY_PROJECT_ID") or "").strip()


def is_antigravity_direct_available() -> bool:
    return bool(_ls_address() and _csrf_token())


def _call_conversation_service(method: str, body: dict[str, Any]) -> dict[str, Any]:
    addr = _ls_address()
    csrf = _csrf_token()
    if not addr or not csrf:
        raise RuntimeError(
            "Antigravity doğrudan bağlantısı bu süreçte aktif değil. "
            "Paneli Antigravity üzerinden başlattığınızda tek tıkla çalışır."
        )
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Antigravity servisi hata döndü ({exc.code}): {err_body}") from exc
    except Exception as exc:
        raise RuntimeError(f"Antigravity servisine bağlanılamadı: {exc}") from exc


def get_conversation_state(conversation_id: str) -> Optional[str]:
    if not conversation_id or not is_antigravity_direct_available():
        return None
    try:
        data = _call_conversation_service("GetConversation", {"conversationId": conversation_id})
        return ((data.get("conversation") or {}).get("state") or {}).get("runState")
    except Exception:
        return None


def launch_workshop_run(
    *,
    run_id: int,
    brief_id: int,
    cafe_name: str,
    city_district: str,
    workshop_count: int,
    user_brief: str,
    generate_story_visuals: bool,
) -> str:
    """Spawn a live Antigravity conversation to execute the 5-agent on-demand workshop brief."""
    prompt = (
        f"Read {SKILL_PATH} and execute the complete 5-agent on-demand cafe workshop production run "
        f"for run_id={run_id}, brief_id={brief_id}.\n\n"
        f"Cafe: {cafe_name}\n"
        f"District / Area to research: {city_district}\n"
        f"Requested workshops: {workshop_count}\n"
        f"Generate 9:16 Story visuals too: {'yes' if generate_story_visuals else 'no'}\n"
        f"Owner Brief / Project Idea:\n{user_brief}\n\n"
        f"IMPORTANT EXECUTION INSTRUCTIONS:\n"
        f"1. Working directory: {BASE_DIR}\n"
        f"2. Python executable: {PYTHON_EXE}\n"
        f"3. Report live progress back to the web dashboard at each stage using:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge update-progress --run-id {run_id} --agent "<agent>" --stage "<stage>" --pct <int> --message "<Turkish status>"`\n'
        f"   Stages in order: `trend_radar` (15-25%), `workshop_curator` (35-45%), `workshop_guide` (50-62%), `instagram_strategist` (72-80%), `visual_designer` (86-95%).\n"
        f"4. Search the real surrounding neighborhood ({city_district}) for nearby cafes/art studios and real TRY workshop prices.\n"
        f"5. Determine local market pricing (`suggested_price_try`, `local_price_range_try`, `pricing_rationale`, `duo_ticket_price_try`) "
        f"and elevate the owner's project with `creative_twists`.\n"
        f"5b. As Agent 3 (**Atölye Teknik Eğitmeni & Malzeme Uzmanı**), include a complete `guide` object matching "
        f"`WorkshopTechnicalGuide` in `app/schemas.py` for EVERY workshop: `overview`, `prep_before_workshop`, "
        f"`detailed_materials` (name, quantity_per_person, how_to_use, pro_tip_or_safety), `step_by_step_guide` "
        f"(step_number, title, duration_minutes, instructions, facilitator_tip), `common_mistakes`, and `cleanup_and_aftercare`.\n"
        f"6. ALWAYS inspect the brand's uploaded assets AND match the best Mongel winged-monkey mascot for EACH workshop topic:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge list-assets`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge match-mascot --category "<category>" --title "<title>"`\n'
        f"   Use the theme-matched Mongel winged-monkey mascot PNG (`assets/ready/logo_mongel_maskot_*.png`) + main Mongel logo + "
        f"brand palette (#FCFCEF, #20284C, #C9D9F1, #3D1534) directly in `image-generator` (Nano Banana) prompts so the exact matched "
        f"Mongel winged-monkey mascot appears naturally fitting the workshop topic (e.g., making candles, shaping a mug, painting, printmaking).\n"
        f"7. Generate real Nano Banana visuals via `image-generator` (3:4 portrait Feed"
        + (" + 9:16 vertical Story" if generate_story_visuals else "")
        + ") — verify the actual saved .jpg/.png paths on disk before ingesting. "
        f"IF `image-generator` fails with quota/HTTP 429, complete the run with `feed_image_path: null` and immediately run "
        f'`"{PYTHON_EXE}" -m app.antigravity_bridge generate-fallback-visual --package-id <PKG_ID> --variant feed --note "quota"` '
        f"(and `story` if enabled) for each created package so the user ALWAYS gets crisp Mongel-mascot branded visuals!\n"
        f"8. Finalize the existing run record by writing a JSON payload and calling:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge complete-run --run-id {run_id} --file "<path-to-json>"`\n'
        f"9. If anything fatally fails, call:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge fail-run --run-id {run_id} --error "<reason>"`\n'
        f"Finish with a concise Turkish summary."
    )

    body: dict[str, Any] = {
        "title": f"Atölye #{run_id} • {city_district}",
        "model": "pro",
        "tags": ["atelier-workshop-studio"],
        "prompt": [{"text": prompt}],
    }
    proj = _project_id()
    if proj:
        body["projectId"] = proj

    resp = _call_conversation_service("CreateConversation", body)
    conv_id = (resp.get("conversation") or {}).get("id") or ""
    if not conv_id:
        raise RuntimeError("Antigravity yeni görev konuşması oluşturamadı.")
    return conv_id


def launch_copy_revision(*, package_id: int, feedback: str) -> str:
    """Spawn an Antigravity agent to revise an existing workshop package's Instagram copy."""
    prompt = (
        f"You are the Instagram Content Strategist for Atelier Workshop Studio (project dir: {BASE_DIR}).\n"
        f"1. Read package #{package_id} and cafe settings by running:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-package --package-id {package_id}`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-settings`\n'
        f"2. Apply the cafe owner's Turkish revision request cleanly without losing structure:\n"
        f"   Owner Feedback: {feedback}\n"
        f"3. Save the updated `instagram` JSON object (matching InstagramContentPackage in app/schemas.py) to a temporary JSON file "
        f"and apply it to the database via:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge update-package-copy --package-id {package_id} --file "<json-path>" --notes "<short note>"`\n'
        f"Reply concisely in Turkish when done."
    )
    body: dict[str, Any] = {
        "title": f"Metin Revizyonu • Paket #{package_id}",
        "model": "flash",
        "tags": ["atelier-workshop-studio", "revision"],
        "prompt": [{"text": prompt}],
    }
    proj = _project_id()
    if proj:
        body["projectId"] = proj
    resp = _call_conversation_service("CreateConversation", body)
    return (resp.get("conversation") or {}).get("id") or ""


def launch_visual_regeneration(
    *,
    package_id: int,
    variant: str,
    feedback: str,
    prompt_override: Optional[str] = None,
) -> str:
    """Spawn an Antigravity agent to regenerate a Nano Banana Feed or Story image for a package."""
    ratio_hint = (
        "3:4 portrait (for Instagram Feed)"
        if variant == "feed"
        else "9:16 vertical (for Instagram Story with clean negative space top/bottom)"
    )
    prompt = (
        f"You are the Visual Creative Director for Mongel Coffee (Atelier Workshop Studio, project dir: {BASE_DIR}).\n"
        f"1. Read package #{package_id}, cafe settings, and match the most suitable Mongel winged-monkey mascot for this workshop's topic:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-package --package-id {package_id}`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-settings`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge match-mascot --category "<workshop.category>" --title "<workshop.title>"`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge list-assets`\n'
        f"2. Use the `image-generator` subagent (Nano Banana, with Model=\"inherit\") to generate ONE new editorial visual for variant `{variant}` ({ratio_hint}).\n"
        f"   - Pass the exact `ready_path` of the matched Mongel winged-monkey mascot PNG and the main Mongel Coffee logo PNG so Nano Banana "
        f"incorporates our exact winged-monkey mascot naturally fitting this workshop's topic and official brand palette (#FCFCEF, #20284C, #C9D9F1, #3D1534).\n"
        f"   - Base prompt override (if any): {prompt_override or '(use existing prompt from package)'}\n"
        f"   - Owner adjustment feedback: {feedback or 'Incorporate the topic-matched Mongel winged-monkey mascot in a warm editorial Mongel Coffee scene with zero garbled text.'}\n"
        f"3. Verify the exact saved image file path on disk, then update the package in SQLite via:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge update-package-visual --package-id {package_id} --variant {variant} --image-path "<saved-image-path>"`\n'
        f"4. AUTOMATIC FALLBACK CHAIN: If `image-generator` fails due to quota/capacity (`ResourceExhausted` / HTTP 429):\n"
        f'   - First try the configured Nano Banana API (which automatically steps down 3 -> 2.1 -> 3.1-flash-lite-image with the Mongel mascot PNG):\n'
        f'     `"{PYTHON_EXE}" -m app.antigravity_bridge generate-api-visual --package-id {package_id} --variant {variant} --feedback "{feedback or ""}"`\n'
        f'   - If no API key is set or API also fails, immediately generate our crisp quota-free Mongel mascot graphic fallback:\n'
        f'     `"{PYTHON_EXE}" -m app.antigravity_bridge generate-fallback-visual --package-id {package_id} --variant {variant} --note "quota"`\n'
        f"Reply concisely in Turkish when done."
    )
    body: dict[str, Any] = {
        "title": f"Görsel Yenileme ({variant}) • Paket #{package_id}",
        "model": "pro",
        "tags": ["atelier-workshop-studio", "visual-regen"],
        "prompt": [{"text": prompt}],
    }
    proj = _project_id()
    if proj:
        body["projectId"] = proj
    resp = _call_conversation_service("CreateConversation", body)
    return (resp.get("conversation") or {}).get("id") or ""


def launch_asset_analysis(
    *,
    asset_id: int,
    asset_name: str,
    asset_category: str,
    ready_path: str,
    cafe_name: str,
    user_notes: str = "",
) -> str:
    """Spawn an Antigravity agent to visually inspect an uploaded asset and generate Mongel ideas."""
    prompt = (
        f"You are the Creative Director for {cafe_name} (Atelier Workshop Studio, dir: {BASE_DIR}).\n"
        f"1. Read the brand settings and inspect the uploaded image file directly using `read_file`:\n"
        f"   Asset ID: #{asset_id} | Name: {asset_name} | Category: {asset_category}\n"
        f"   Normalized PNG file path: {ready_path}\n"
        f"   Owner note: {user_notes or '(none)'}\n"
        f'   Also run `"{PYTHON_EXE}" -m app.antigravity_bridge read-settings` for brand tone & palette.\n'
        f"2. Analyze what you see in the image (style, composition, mood, colors, craft/mascot details) and write "
        f"a crisp, actionable Turkish creative brief (5-8 bullet points) explaining:\n"
        f"   - Bu görselin/logonun güçlü görsel özellikleri ve renk/doku atmosferi\n"
        f"   - {cafe_name} markasına (kanatlı maymun / Mongel kimliğine) nasıl uyarlanabileceği\n"
        f"   - Bundan çıkabilecek 2 özgün workshop veya Instagram afiş/post fikri\n"
        f"   - Görsel ajanların (Nano Banana) bunu referans alırken dikkat etmesi gereken sanat yönetimi ipucu\n"
        f"3. Save that Turkish text to a temporary UTF-8 file and store it on the asset via:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge save-asset-ideas --asset-id {asset_id} --file "<txt-path>"`\n'
        f"Reply concisely in Turkish when saved."
    )
    body: dict[str, Any] = {
        "title": f"Asset Analizi • {asset_name}",
        "model": "flash",
        "tags": ["atelier-workshop-studio", "asset-analysis"],
        "prompt": [{"text": prompt}],
    }
    proj = _project_id()
    if proj:
        body["projectId"] = proj
    resp = _call_conversation_service("CreateConversation", body)
    return (resp.get("conversation") or {}).get("id") or ""


def launch_workshop_guide_generation(*, package_id: int, extra_notes: str = "") -> str:
    """Spawn Agent 3 (Atölye Teknik Eğitmeni & Malzeme Uzmanı) to generate a complete making guide."""
    prompt = (
        f"You are Agent 3 — **Atölye Teknik Eğitmeni & Malzeme Uzmanı** for Mongel Coffee (Atelier Workshop Studio, dir: {BASE_DIR}).\n"
        f"1. Read package #{package_id} and cafe settings by running:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-package --package-id {package_id}`\n'
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge read-settings`\n'
        f"2. Write a practical, crystal-clear Turkish hands-on workshop instruction manual matching `WorkshopTechnicalGuide` in `app/schemas.py`:\n"
        f"   - `overview`: Atölyenin teknik özeti ve başlangıç seviyesine uygunluğu (2 cümle)\n"
        f"   - `prep_before_workshop`: Atölyeden 30-60 dk önce kafe masasında yapılacak hazırlıklar (4-6 madde)\n"
        f"   - `detailed_materials`: Her malzeme için `name`, `quantity_per_person`, `how_to_use` (tam olarak nasıl hazırlanır/uygulanır), `pro_tip_or_safety` (püf noktası / güvenlik / temizlik)\n"
        f"   - `step_by_step_guide`: Sıfırdan bitmiş esere kadar 5-7 adımlık uygulamalı yapım aşamaları (`step_number`, `title`, `duration_minutes`, `instructions`, `facilitator_tip`)\n"
        f"   - `common_mistakes`: Yeni başlayanların en sık yaptığı 3-4 hata ve anında kurtarma çözümü\n"
        f"   - `cleanup_and_aftercare`: Atölye sonu temizlik, kurutma/fırınlama ve katılımcıya eve götürürken bakım talimatı\n"
        f"   Owner extra instructions: {extra_notes or '(yok)'}\n"
        f"3. Save the JSON object to a temporary UTF-8 file and store it on the package via:\n"
        f'   `"{PYTHON_EXE}" -m app.antigravity_bridge update-package-guide --package-id {package_id} --file "<json-path>"`\n'
        f"Reply concisely in Turkish when saved."
    )
    body: dict[str, Any] = {
        "title": f"Yapım & Malzeme Rehberi • Paket #{package_id}",
        "model": "flash",
        "tags": ["atelier-workshop-studio", "workshop-guide"],
        "prompt": [{"text": prompt}],
    }
    proj = _project_id()
    if proj:
        body["projectId"] = proj
    resp = _call_conversation_service("CreateConversation", body)
    return (resp.get("conversation") or {}).get("id") or ""

"""End-to-end tests for 100% API-less Antigravity-native Atelier Workshop Studio."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

import app.antigravity_bridge as bridge
import app.database as db
import app.exporter as exporter
import app.main as main_mod
from app.agents.demo_engine import (
    generate_demo_instagram_package,
    generate_demo_trend_report,
    generate_demo_workshops,
)
from app.schemas import CafeSettings, InstagramContentPackage, TrendReportStructured, WorkshopProposalBatch


def test_pydantic_schemas_generate_valid_json_schema():
    for model in (TrendReportStructured, WorkshopProposalBatch, InstagramContentPackage):
        schema = model.model_json_schema()
        assert schema["type"] == "object"
        assert "properties" in schema


def test_api_less_antigravity_workflow_and_html_zip_export(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_atelier.db"
    test_images = tmp_path / "images"
    test_images.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "IMAGES_DIR", test_images)
    monkeypatch.setattr(bridge, "IMAGES_DIR", test_images)
    monkeypatch.setattr(exporter, "IMAGES_DIR", test_images)

    # Simulate live Antigravity direct connection without actually spawning external conversations
    monkeypatch.setattr(main_mod, "is_antigravity_direct_available", lambda: True)
    monkeypatch.setattr(main_mod, "launch_workshop_run", lambda **kwargs: "conv-test-123")
    monkeypatch.setattr(main_mod, "launch_copy_revision", lambda **kwargs: "conv-rev-456")
    monkeypatch.setattr(main_mod, "launch_visual_regeneration", lambda **kwargs: "conv-vis-789")
    monkeypatch.setattr(main_mod, "get_conversation_state", lambda cid: "RUN_STATE_RUNNING")

    sample_feed = tmp_path / "nano_feed.jpg"
    sample_story = tmp_path / "nano_story.jpg"
    Image.new("RGB", (600, 800), (245, 238, 228)).save(sample_feed)
    Image.new("RGB", (540, 960), (235, 224, 210)).save(sample_story)

    with TestClient(main_mod.app) as client:
        # 1) Dashboard loads cleanly
        res = client.get("/")
        assert res.status_code == 200
        assert "Antigravity Doğrudan Bağlı" in res.text

        # 2) Cafe profile GET & PUT (including masked optional Nano Banana API key)
        upd = client.put(
            "/api/settings",
            json={
                "cafe_name": "Moda Seramik & Kahve",
                "city_district": "İzmir, Alsancak",
                "gemini_api_key": "AIzaSyTestFakeKey1234567890",
                "image_model": "gemini-nano-banana-3",
            },
        )
        assert upd.status_code == 200
        assert upd.json()["settings"]["cafe_name"] == "Moda Seramik & Kahve"
        assert upd.json()["settings"]["has_api_key"] is True
        assert upd.json()["settings"]["gemini_api_key"] == ""

        # 3) Launch an on-demand brief directly to Antigravity
        launch = client.post(
            "/api/briefs/launch",
            json={
                "city_district": "İzmir, Alsancak",
                "workshop_count": 2,
                "user_brief": "Bu hafta 2 atölye yapacağım: seramik kupa ve botanik soya mumu.",
                "generate_story_visuals": True,
            },
        )
        assert launch.status_code == 200
        body = launch.json()
        assert body["launched_directly"] is True
        assert body["conversation_id"] == "conv-test-123"
        run_id = body["run_id"]
        brief_id = body["brief"]["id"]

        # 4) Simulate Antigravity reporting live progress + completing the run
        db.append_run_log(
            run_id,
            agent="Bölge & Pazar Araştırmacısı",
            stage="trend_radar",
            status="running",
            message="Alsancak çevresindeki atölyeler ve fiyatlar araştırıldı.",
            progress_pct=35,
        )

        settings = CafeSettings(cafe_name="Moda Seramik & Kahve", city_district="İzmir, Alsancak")
        report, citations = generate_demo_trend_report(settings, "Alsancak 2 atölye")
        workshops = generate_demo_workshops(settings, count=2)
        payload = {
            "brief_id": brief_id,
            "custom_focus": "Alsancak 2 atölye",
            "trend_report": report.model_dump(),
            "citations": citations,
            "packages": [
                {
                    "workshop": ws.model_dump(),
                    "instagram": generate_demo_instagram_package(settings, ws).model_dump(),
                    "feed_image_path": str(sample_feed),
                    "story_image_path": str(sample_story),
                }
                for ws in workshops
            ],
        }
        comp = bridge.complete_antigravity_run(run_id, payload)
        assert comp["count"] == 2

        # Verify run completed and packages created
        run_resp = client.get(f"/api/runs/{run_id}").json()
        assert run_resp["run"]["status"] == "completed"
        assert run_resp["run"]["progress_pct"] == 100
        assert len(run_resp["packages"]) == 2

        pkg_id = run_resp["packages"][0]["id"]

        # 5) Approve, trigger Antigravity copy & visual revisions
        patch = client.patch(f"/api/packages/{pkg_id}", json={"status": "approved", "suggested_price_try": 1390})
        assert patch.status_code == 200
        assert patch.json()["package"]["status"] == "approved"

        rev_copy = client.post(f"/api/packages/{pkg_id}/regenerate-copy", json={"feedback": "Daha samimi olsun"})
        assert rev_copy.status_code == 200
        assert rev_copy.json()["queued"] is True

        rev_vis = client.post(f"/api/packages/{pkg_id}/regenerate-visual", json={"variant": "feed", "feedback": "Daha sıcak ışık"})
        assert rev_vis.status_code == 200
        assert rev_vis.json()["queued"] is True

        # 6) Export printable HTML + visuals ZIP
        z_res = client.get(f"/api/packages/{pkg_id}/export")
        assert z_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_res.content), "r") as zf:
            names = set(zf.namelist())
            assert "01_instagram_feed_4x5.jpg" in names
            assert "02_instagram_story_9x16.jpg" in names
            assert "03_instagram_post_metni.txt" in names
            assert "04_instagram_icerik_plani.html" in names
            assert "05_workshop_operasyon_plani.html" in names
            ops_html = zf.read("05_workshop_operasyon_plani.html").decode("utf-8")
            assert "Bölgeye Göre Fiyatlandırma Analizi" in ops_html
            assert "Fikri Geliştiren Yaratıcı Dokunuşlar" in ops_html


def test_universal_asset_upload_svg_webp_and_logo_overlay(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_assets.db"
    test_images = tmp_path / "images"
    test_orig = tmp_path / "assets" / "originals"
    test_ready = tmp_path / "assets" / "ready"
    for d in (test_images, test_orig, test_ready):
        d.mkdir(parents=True, exist_ok=True)

    import app.asset_manager as am

    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "IMAGES_DIR", test_images)
    monkeypatch.setattr(db, "ASSETS_ORIGINALS_DIR", test_orig)
    monkeypatch.setattr(db, "ASSETS_READY_DIR", test_ready)
    monkeypatch.setattr(am, "IMAGES_DIR", test_images)
    monkeypatch.setattr(am, "ASSETS_ORIGINALS_DIR", test_orig)
    monkeypatch.setattr(am, "ASSETS_READY_DIR", test_ready)
    monkeypatch.setattr(bridge, "IMAGES_DIR", test_images)
    monkeypatch.setattr(main_mod, "is_antigravity_direct_available", lambda: True)
    monkeypatch.setattr(main_mod, "launch_asset_analysis", lambda **kwargs: "conv-asset-1")

    # 1) Create a real SVG vector logo (Mongel winged-monkey style vector)
    svg_bytes = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240">'
        b'<circle cx="120" cy="120" r="90" fill="#C4633E"/>'
        b'<circle cx="120" cy="120" r="45" fill="#FFFDF9"/>'
        b'</svg>'
    )
    # 2) Create a WEBP inspiration image
    webp_buf = io.BytesIO()
    Image.new("RGB", (500, 625), (90, 112, 88)).save(webp_buf, format="WEBP")
    webp_bytes = webp_buf.getvalue()

    with TestClient(main_mod.app) as client:
        # Upload SVG vector logo
        up_svg = client.post(
            "/api/assets/upload",
            files=[("files", ("mongel_kanatli_logo_01.svg", svg_bytes, "image/svg+xml"))],
            data={"category": "logo", "user_notes": "Mongel kanatlı maymun ana logo"},
        )
        assert up_svg.status_code == 200
        logo_asset = up_svg.json()["uploaded"][0]
        assert logo_asset["original_ext"] == ".svg"
        assert logo_asset["ready_url"].endswith(".png")
        assert Path(logo_asset["ready_path"]).exists()
        assert len(logo_asset["palette"]) >= 1

        # Upload WEBP inspiration image
        up_webp = client.post(
            "/api/assets/upload",
            files=[("files", ("pinterest_ilham.webp", webp_bytes, "image/webp"))],
            data={"category": "inspiration", "user_notes": "Bu renk ve poster dokusu harika"},
        )
        assert up_webp.status_code == 200
        insp_asset = up_webp.json()["uploaded"][0]
        assert insp_asset["original_ext"] == ".webp"
        assert Path(insp_asset["ready_path"]).exists()

        # Trigger Antigravity analysis on inspiration asset
        an = client.post(f"/api/assets/{insp_asset['id']}/analyze")
        assert an.status_code == 200
        assert an.json()["queued"] is True

        # Create a package and stamp the converted SVG Mongel logo onto its Feed image
        sample_feed = tmp_path / "base_feed.jpg"
        Image.new("RGB", (800, 1000), (240, 232, 220)).save(sample_feed)
        settings = CafeSettings(cafe_name="Mongel")
        report, citations = generate_demo_trend_report(settings)
        ws = generate_demo_workshops(settings, count=1)[0]
        ig = generate_demo_instagram_package(settings, ws)
        ing = bridge.ingest_antigravity_payload(
            {
                "trend_report": report.model_dump(),
                "citations": citations,
                "packages": [
                    {
                        "workshop": ws.model_dump(),
                        "instagram": ig.model_dump(),
                        "feed_image_path": str(sample_feed),
                    }
                ],
            }
        )
        pkg_id = ing["package_ids"][0]

        stamp = client.post(
            f"/api/packages/{pkg_id}/apply-logo",
            json={
                "asset_id": logo_asset["id"],
                "variant": "feed",
                "position": "bottom-right",
                "scale_pct": 20,
                "opacity_pct": 95,
            },
        )
        assert stamp.status_code == 200
        new_url = stamp.json()["image_url"]
        assert new_url.startswith("/media/images/pkg")
        assert (test_images / new_url.replace("/media/images/", "")).exists()


def test_nirvana_features_carousel_qr_finance_mascot_and_calendar(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_nirvana.db"
    test_images = tmp_path / "images"
    test_orig = tmp_path / "assets" / "originals"
    test_ready = tmp_path / "assets" / "ready"
    for d in (test_images, test_orig, test_ready):
        d.mkdir(parents=True, exist_ok=True)

    import app.asset_manager as am
    import app.design_studio as ds

    for mod in (db, am, ds, bridge, exporter):
        if hasattr(mod, "IMAGES_DIR"):
            monkeypatch.setattr(mod, "IMAGES_DIR", test_images)
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "ASSETS_DIR", tmp_path / "assets")
    monkeypatch.setattr(db, "ASSETS_ORIGINALS_DIR", test_orig)
    monkeypatch.setattr(db, "ASSETS_READY_DIR", test_ready)
    monkeypatch.setattr(am, "ASSETS_ORIGINALS_DIR", test_orig)
    monkeypatch.setattr(am, "ASSETS_READY_DIR", test_ready)

    svg_ceramic = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">'
        b'<circle cx="100" cy="100" r="80" fill="#C4633E"/></svg>'
    )
    svg_candle = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">'
        b'<rect width="180" height="180" x="10" y="10" fill="#4B6A53"/></svg>'
    )

    sample_feed = tmp_path / "feed.jpg"
    Image.new("RGB", (900, 1200), (210, 180, 150)).save(sample_feed)

    with TestClient(main_mod.app) as client:
        # #5 Upload 2 Mongel mascot logos with mood_tags
        r1 = client.post(
            "/api/assets/upload",
            files=[("files", ("mongel_seramik_maskot.svg", svg_ceramic, "image/svg+xml"))],
            data={"category": "logo", "mood_tags": "Seramik & Kil, Kahve & Matcha"},
        )
        assert r1.status_code == 200
        assert "Seramik & Kil" in r1.json()["uploaded"][0]["mood_tags"]

        r2 = client.post(
            "/api/assets/upload",
            files=[("files", ("mongel_mum_maskot.svg", svg_candle, "image/svg+xml"))],
            data={"category": "logo", "mood_tags": "Mum & Huzur"},
        )
        assert r2.status_code == 200

        # Ingest 2 workshops (1 Seramik, 1 Mum)
        settings = CafeSettings(cafe_name="Mongel", instagram_handle="@mongel")
        report, citations = generate_demo_trend_report(settings)
        workshops = generate_demo_workshops(settings, count=2)
        ing = bridge.ingest_antigravity_payload(
            {
                "trend_report": report.model_dump(),
                "citations": citations,
                "packages": [
                    {
                        "workshop": ws.model_dump(),
                        "instagram": generate_demo_instagram_package(settings, ws).model_dump(),
                        "feed_image_path": str(sample_feed),
                    }
                    for ws in workshops
                ],
            }
        )
        pkg_seramik_id, pkg_mum_id = ing["package_ids"][0], ing["package_ids"][1]

        # #1 + #5 Auto-matched 4-slide PNG Carousel
        car = client.post(f"/api/packages/{pkg_seramik_id}/build-carousel", json={})
        assert car.status_code == 200
        car_data = car.json()
        assert len(car_data["carousel_urls"]) == 4
        assert "seramik" in (car_data["matched_logo"] or "").lower()
        for u in car_data["carousel_urls"]:
            p = test_images / u.replace("/media/images/", "")
            assert p.exists()
            with Image.open(p) as im:
                assert im.size == (1080, 1350)

        # #1 A4 Cafe QR Poster
        pos = client.post(f"/api/packages/{pkg_seramik_id}/build-poster", json={})
        assert pos.status_code == 200
        poster_path = test_images / pos.json()["poster_image_url"].replace("/media/images/", "")
        assert poster_path.exists()
        with Image.open(poster_path) as pim:
            assert pim.size == (1240, 1754)

        # Quota-free Mongel mascot fallback visual (9:16 Story & 4:5 Feed)
        fb_story = client.post(
            f"/api/packages/{pkg_mum_id}/build-branded-visual",
            json={"variant": "story", "feedback": "Sıcak kış akşamı"},
        )
        assert fb_story.status_code == 200
        assert "mum" in (fb_story.json()["matched_mascot"] or "").lower()
        fb_story_path = test_images / fb_story.json()["image_url"].replace("/media/images/", "")
        assert fb_story_path.exists()
        with Image.open(fb_story_path) as fim:
            assert fim.size == (1080, 1920)

        # Nano Banana API with Mongel mascot reference & automatic model step-down (3 -> 2.1)
        client.put(
            "/api/settings",
            json={"gemini_api_key": "AIzaTestKeyForUnitTest999", "image_model": "gemini-nano-banana-3"},
        )
        import app.agents.gemini_client as gc

        monkeypatch.setattr(gc, "IMAGES_DIR", test_images)
        called_models: list[str] = []
        captured_inputs: list = []

        def fake_call(self, *, model_name, input_payload, aspect_ratio, image_size):
            called_models.append(model_name)
            captured_inputs.append(input_payload)
            if model_name == "gemini-nano-banana-3":
                raise RuntimeError("429 ResourceExhausted")
            buf = io.BytesIO()
            Image.new("RGB", (600, 750), (252, 252, 239)).save(buf, format="PNG")
            return buf.getvalue(), "image/png"

        monkeypatch.setattr(gc.GeminiStudioClient, "_call_single_image_model", fake_call)
        api_vis = client.post(
            f"/api/packages/{pkg_mum_id}/generate-api-visual",
            json={"variant": "feed", "feedback": "Maymun mum yapsın görselde"},
        )
        assert api_vis.status_code == 200
        body = api_vis.json()
        assert body["fallback_used"] is False
        assert body["model_used"] == "gemini-nano-banana-2.1"
        assert called_models == ["gemini-nano-banana-3", "gemini-nano-banana-2.1"]
        assert isinstance(captured_inputs[0], list)
        assert any(block.get("type") == "image" for block in captured_inputs[0])
        assert "mum" in (body["matched_mascot"] or "").lower()

        # #2 Workshop Finance Calculator
        fin_res = client.put(
            f"/api/packages/{pkg_seramik_id}/finance",
            json={
                "material_cost_per_person_try": 280,
                "cafe_pairing_cost_per_person_try": 120,
                "instructor_fee_total_try": 2400,
                "instructor_share_pct": 0,
                "other_fixed_cost_try": 400,
            },
        )
        assert fin_res.status_code == 200
        fs = fin_res.json()["package"]["finance_summary"]
        assert fs["break_even_attendees"] == 3
        assert fs["scenarios"]["occ_100"]["net_profit_try"] > 0

        # Agent 3: Technical Material Usage & Step-by-Step Guide
        monkeypatch.setattr(main_mod, "is_antigravity_direct_available", lambda: True)
        monkeypatch.setattr(main_mod, "launch_workshop_guide_generation", lambda **kwargs: "conv-guide-1")
        g_trig = client.post(f"/api/packages/{pkg_seramik_id}/generate-guide", json={"extra_notes": "Başlangıç seviyesi"})
        assert g_trig.status_code == 200
        assert g_trig.json()["queued"] is True

        db.update_workshop_package(
            pkg_seramik_id,
            guide={
                "overview": "Başlangıç seviyesine uygun 2.5 saatlik seramik kupa rehberi.",
                "prep_before_workshop": ["Keten örtü ser", "Her kişiye 500 gr kil ayır"],
                "detailed_materials": [
                    {
                        "name": "Stoneware Seramik Çamuru",
                        "quantity_per_person": "500 gr",
                        "how_to_use": "Avuç içinde 3 dk yoğurup top haline getirin, başparmakla çimdikleyerek duvarları açın.",
                        "pro_tip_or_safety": "Çatlamayı önlemek için parmakları hafif nemli tutun.",
                    }
                ],
                "step_by_step_guide": [
                    {
                        "step_number": 1,
                        "title": "Kil Yoğurma & Form Açma",
                        "duration_minutes": 30,
                        "instructions": "Hava kabarcıklarını almak için çamuru masada dairesel bastırarak yoğurun.",
                        "facilitator_tip": "Duvar kalınlığının 5-7 mm altına düşmemesini kontrol edin.",
                    }
                ],
                "common_mistakes": ["Kenarları çok inceltmek — ıslak parmakla üstten hafifçe bastırıp kalınlaştırın."],
                "cleanup_and_aftercare": "Masayı nemli süngerle silin; kupaları 5 gün oda sıcaklığında kurumaya bırakın.",
            },
        )

        # ZIP export now includes all 4 carousel PNGs + A4 QR poster + finance HTML + technical guide HTML
        z_res = client.get(f"/api/packages/{pkg_seramik_id}/export")
        assert z_res.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_res.content), "r") as zf:
            names = set(zf.namelist())
            assert "06_carousel_slayt_1.png" in names
            assert "06_carousel_slayt_4.png" in names
            assert "07_kafe_cam_afisi_a4_qr.png" in names
            assert "08_yapim_ve_malzeme_rehberi.html" in names
            ops_html = zf.read("05_workshop_operasyon_plani.html").decode("utf-8")
            assert "Başabaş (Masraf Çıkışı)" in ops_html
            guide_html = zf.read("08_yapim_ve_malzeme_rehberi.html").decode("utf-8")
            assert "Stoneware Seramik Çamuru" in guide_html
            assert "Kil Yoğurma" in guide_html

        # #6 Monthly Calendar Poster Builder (both 4:5 IG & A4 QR)
        cal = client.post(
            "/api/calendar/generate",
            json={
                "title": "Mongel Ocak Atölye Takvimi",
                "subtitle": "Kahveni yudumlarken üret!",
                "package_ids": [pkg_seramik_id, pkg_mum_id],
            },
        )
        assert cal.status_code == 200
        cal_body = cal.json()
        assert (test_images / cal_body["instagram_url"].replace("/media/images/", "")).exists()
        assert (test_images / cal_body["print_qr_url"].replace("/media/images/", "")).exists()

        # Bulk-clear approval queue
        clr = client.delete("/api/packages?status=all")
        assert clr.status_code == 200
        assert clr.json()["deleted_count"] == 2
        assert client.get("/api/packages").json()["packages"] == []



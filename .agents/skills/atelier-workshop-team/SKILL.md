---
name: atelier-workshop-team
description: >-
  100% API-key-free on-demand Cafe Workshop, Local Market Pricing & Instagram Production team
  running natively on Antigravity. Takes the cafe owner's brief (triggered directly from the
  Atelier Workshop Studio web panel or from chat), researches the surrounding neighborhood's
  cafes/studios and real local workshop prices, upgrades the user's idea with creative twists,
  generates Nano Banana Instagram visuals, and pushes live progress + final HTML/ZIP packages
  directly into Atelier Workshop Studio.
---

# Atelier Workshop Team (100% API-Less Antigravity Native)

Use this procedure whenever triggered by the Atelier Workshop Studio web panel (`run_id` provided) OR directly by the user in chat. No external Gemini API key is ever required.

## Project Location

- Project directory: `C:\Users\Emir\.gemini\antigravity\scratch\atelier-workshop-studio`
- Python executable: `C:\Users\Emir\.gemini\antigravity\scratch\atelier-workshop-studio\.venv\Scripts\python.exe`
- Web Dashboard: `http://127.0.0.1:8095`

## 5-Stage On-Demand Workflow

### Step 1 — Read Cafe Profile, Brief & Brand Assets (`assets/`)
Run from the project directory:
```powershell
cd C:\Users\Emir\.gemini\antigravity\scratch\atelier-workshop-studio
.\.venv\Scripts\python.exe -m app.antigravity_bridge read-settings
.\.venv\Scripts\python.exe -m app.antigravity_bridge read-brief
.\.venv\Scripts\python.exe -m app.antigravity_bridge list-assets
```
Review ALL active assets returned by `list-assets`:
- **Active Brand Logos (`category == "logo"`)**: e.g. **Mongel** (Monkey + Angel — winged monkey) vector logos already normalized to high-res transparent PNGs under `assets/ready/`.
- **Active Inspiration / Poster Ref / Cafe Photos (`inspiration`, `poster_ref`, `cafe_photo`)**: Inspect their converted PNGs (`ready_path`) via `read_file` and incorporate their `user_notes`, `palette`, and `ai_idea_notes` into workshop ideation and visual art direction!
If `run_id` was provided by the web panel, report live progress at each stage:
```powershell
.\.venv\Scripts\python.exe -m app.antigravity_bridge update-progress --run-id <RUN_ID> --agent "<Agent>" --stage "<stage>" --pct <PCT> --message "<Turkish message>"
```
Stages: `trend_radar`, `workshop_curator`, `workshop_guide`, `instagram_strategist`, `visual_designer`.

### Step 2 — Local Neighborhood & Price Benchmarking (`search_web`)
Run 2-3 focused `search_web` queries for the exact `<city_district>`:
1. Real cafes, art studios, and workshop ticket prices (TRY) in and around `<city_district>` (Biletino, Workshopie, Bubilet, Biletix, Instagram).
2. Trends & creative twists related to the user's proposed workshop ideas.
3. High-converting Instagram Carousel/Story/Reels formats for those exact workshops.

### Step 3 — Project Upgrade, Local Pricing, Technical Guide & Instagram Strategy
For each requested workshop (`workshop_count`):
- **Upgrade the owner's project** and add 2-3 concrete `creative_twists`.
- **Determine local market pricing**: set `suggested_price_try`, `local_price_range_try`, `pricing_rationale`, and `duo_ticket_price_try` grounded in real neighborhood prices.
- **Agent 3 — Atölye Teknik Eğitmeni & Malzeme Uzmanı (`guide`)**: Build a complete `WorkshopTechnicalGuide` object (`overview`, `prep_before_workshop`, `detailed_materials` with `name`/`quantity_per_person`/`how_to_use`/`pro_tip_or_safety`, `step_by_step_guide` with `step_number`/`title`/`duration_minutes`/`instructions`/`facilitator_tip`, `common_mistakes`, `cleanup_and_aftercare`) so anyone at the cafe can prepare and run the workshop step-by-step!
- **Instagram package**: natural editorial Turkish `hook_line`, `caption`, `hashtags`, `best_posting_time`, 4-slide `carousel_slides`, 3-frame `story_sequence`, `reels_idea`, plus zero-text English `feed_image_prompt` and `story_image_prompt`.

### Step 4 — Generate Real Nano Banana Visuals (`image-generator`) Using Topic-Matched Mongel Mascot
For each workshop, first find the best topic-matched Mongel winged-monkey mascot PNG:
```powershell
.\.venv\Scripts\python.exe -m app.antigravity_bridge match-mascot --category "<workshop.category>" --title "<workshop.title>"
```
Launch `image-generator` subagents in parallel for each workshop (`3:4` portrait Feed + optional `9:16` vertical Story with calm negative space top/bottom for stickers), explicitly passing the exact `ready_path` of the matched Mongel winged-monkey mascot PNG + the main Mongel Coffee logo PNG so Nano Banana incorporates the topic-matched Mongel mascot and official palette (`#FCFCEF`, `#20284C`, `#C9D9F1`, `#3D1534`).
- Always verify the exact saved `.jpg`/`.png` file paths exist on disk in the conversation's artifact directory before completing the run.
- **Automatic Quota Fallback (HTTP 429):** If `image-generator` hits quota exhaustion (`ResourceExhausted` / HTTP 429), complete the run with `null` image paths and immediately run `.\.venv\Scripts\python.exe -m app.antigravity_bridge generate-fallback-visual --package-id <PKG_ID> --variant feed --note "quota"` (and `--variant story` if enabled) so the user always gets crisp, on-brand Mongel mascot visuals!

### Step 5 — Complete Run Into Atelier Workshop Studio
Write a UTF-8 JSON file matching `app/schemas.py` (`brief_id`, `custom_focus`, `trend_report`, `citations`, `packages`), then call:
- If `run_id` already exists (triggered from the web panel):
  ```powershell
  .\.venv\Scripts\python.exe -m app.antigravity_bridge complete-run --run-id <RUN_ID> --file "<path-to-json>"
  ```
- If triggered from chat without a pre-created `run_id`:
  ```powershell
  .\.venv\Scripts\python.exe -m app.antigravity_bridge ingest --file "<path-to-json>"
  ```
If an unrecoverable error happens on an existing `run_id`, mark it cleanly:
```powershell
.\.venv\Scripts\python.exe -m app.antigravity_bridge fail-run --run-id <RUN_ID> --error "<reason>"
```

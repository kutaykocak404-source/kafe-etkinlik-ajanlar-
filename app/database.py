"""SQLite persistence layer for Atelier Workshop Studio."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.schemas import CafeSettings

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
IMAGES_DIR = DATA_DIR / "generated_images"
EXPORTS_DIR = DATA_DIR / "exports"
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_ORIGINALS_DIR = ASSETS_DIR / "originals"
ASSETS_READY_DIR = ASSETS_DIR / "ready"
DB_PATH = Path(os.getenv("ATELIER_DB_PATH", str(DATA_DIR / "atelier_studio.db")))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_ORIGINALS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_READY_DIR.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    ensure_dirs()
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cafe_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                settings_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pipeline_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trigger_type TEXT NOT NULL,
                custom_focus TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL DEFAULT 'antigravity',
                status TEXT NOT NULL DEFAULT 'running',
                current_stage TEXT NOT NULL DEFAULT 'initializing',
                progress_pct INTEGER NOT NULL DEFAULT 0,
                conversation_id TEXT NOT NULL DEFAULT '',
                trend_report_json TEXT,
                citations_json TEXT NOT NULL DEFAULT '[]',
                logs_json TEXT NOT NULL DEFAULT '[]',
                error_message TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS workshop_packages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_review',
                workshop_json TEXT NOT NULL,
                instagram_json TEXT NOT NULL,
                feed_image_url TEXT,
                story_image_url TEXT,
                reviewer_notes TEXT NOT NULL DEFAULT '',
                scheduled_publish_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES pipeline_runs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS workshop_briefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_district TEXT NOT NULL,
                workshop_count INTEGER NOT NULL DEFAULT 2,
                user_brief TEXT NOT NULL,
                generate_story_visuals INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'queued',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS brand_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'logo',
                original_filename TEXT NOT NULL,
                original_ext TEXT NOT NULL,
                original_path TEXT NOT NULL,
                ready_path TEXT NOT NULL,
                ready_url TEXT NOT NULL,
                width INTEGER NOT NULL DEFAULT 0,
                height INTEGER NOT NULL DEFAULT 0,
                palette_json TEXT NOT NULL DEFAULT '[]',
                user_notes TEXT NOT NULL DEFAULT '',
                ai_idea_notes TEXT NOT NULL DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )

        existing = conn.execute("SELECT id FROM cafe_settings WHERE id = 1").fetchone()
        if not existing:
            default = CafeSettings(updated_at=utc_now_iso())
            conn.execute(
                "INSERT INTO cafe_settings (id, settings_json, updated_at) VALUES (1, ?, ?)",
                (default.model_dump_json(), default.updated_at),
            )

        # Safe schema migrations for existing DBs
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(pipeline_runs)").fetchall()}
        if "conversation_id" not in cols:
            conn.execute("ALTER TABLE pipeline_runs ADD COLUMN conversation_id TEXT NOT NULL DEFAULT ''")

        pkg_cols = {row["name"] for row in conn.execute("PRAGMA table_info(workshop_packages)").fetchall()}
        if "finance_json" not in pkg_cols:
            conn.execute("ALTER TABLE workshop_packages ADD COLUMN finance_json TEXT NOT NULL DEFAULT '{}'")
        if "carousel_urls_json" not in pkg_cols:
            conn.execute("ALTER TABLE workshop_packages ADD COLUMN carousel_urls_json TEXT NOT NULL DEFAULT '[]'")
        if "poster_image_url" not in pkg_cols:
            conn.execute("ALTER TABLE workshop_packages ADD COLUMN poster_image_url TEXT")
        if "guide_json" not in pkg_cols:
            conn.execute("ALTER TABLE workshop_packages ADD COLUMN guide_json TEXT NOT NULL DEFAULT '{}'")

        asset_cols = {row["name"] for row in conn.execute("PRAGMA table_info(brand_assets)").fetchall()}
        if "mood_tags_json" not in asset_cols:
            conn.execute("ALTER TABLE brand_assets ADD COLUMN mood_tags_json TEXT NOT NULL DEFAULT '[]'")

        # Auto-seed bundled brand assets from assets/manifest.json on fresh installs
        manifest_path = ASSETS_DIR / "manifest.json"
        asset_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM brand_assets").fetchone()["cnt"]
        if asset_cnt == 0 and manifest_path.exists():
            try:
                seed_items = json.loads(manifest_path.read_text(encoding="utf-8"))
                now = utc_now_iso()
                for item in seed_items:
                    orig_rel = item.get("original_rel", "")
                    ready_rel = item.get("ready_rel", "")
                    ready_abs = (BASE_DIR / ready_rel).resolve()
                    orig_abs = (BASE_DIR / orig_rel).resolve() if orig_rel else ready_abs
                    if not ready_abs.exists():
                        continue
                    conn.execute(
                        """
                        INSERT INTO brand_assets (
                            name, category, original_filename, original_ext, original_path,
                            ready_path, ready_url, width, height, palette_json, mood_tags_json,
                            user_notes, ai_idea_notes, is_active, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item.get("name", "Asset"),
                            item.get("category", "logo"),
                            item.get("original_filename", ready_abs.name),
                            item.get("original_ext", ".png"),
                            str(orig_abs),
                            str(ready_abs),
                            item.get("ready_url", f"/media/assets/{ready_abs.name}"),
                            int(item.get("width", 0)),
                            int(item.get("height", 0)),
                            json.dumps(item.get("palette", []), ensure_ascii=False),
                            json.dumps(item.get("mood_tags", []), ensure_ascii=False),
                            item.get("user_notes", ""),
                            item.get("ai_idea_notes", ""),
                            1 if item.get("is_active", True) else 0,
                            now,
                            now,
                        ),
                    )
            except Exception:
                pass


def get_settings(db_path: Optional[Path] = None) -> CafeSettings:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT settings_json FROM cafe_settings WHERE id = 1").fetchone()
        if not row:
            default = CafeSettings(updated_at=utc_now_iso())
            conn.execute(
                "INSERT INTO cafe_settings (id, settings_json, updated_at) VALUES (1, ?, ?)",
                (default.model_dump_json(), default.updated_at),
            )
            return default
        return CafeSettings.model_validate_json(row["settings_json"])


def save_settings(settings: CafeSettings, db_path: Optional[Path] = None) -> CafeSettings:
    settings.updated_at = utc_now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO cafe_settings (id, settings_json, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                settings_json = excluded.settings_json,
                updated_at = excluded.updated_at
            """,
            (settings.model_dump_json(), settings.updated_at),
        )
    return settings


def create_pipeline_run(
    trigger_type: str,
    custom_focus: str = "",
    mode: str = "live",
    db_path: Optional[Path] = None,
) -> int:
    now = utc_now_iso()
    with get_conn(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO pipeline_runs (
                trigger_type, custom_focus, mode, status, current_stage, progress_pct,
                citations_json, logs_json, created_at
            ) VALUES (?, ?, ?, 'running', 'trend_radar', 5, '[]', '[]', ?)
            """,
            (trigger_type, custom_focus, mode, now),
        )
        return int(cursor.lastrowid)


def append_run_log(
    run_id: int,
    agent: str,
    stage: str,
    status: str,
    message: str,
    progress_pct: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> None:
    entry = {
        "timestamp": utc_now_iso(),
        "agent": agent,
        "stage": stage,
        "status": status,
        "message": message,
    }
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT logs_json, progress_pct FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return
        logs = json.loads(row["logs_json"] or "[]")
        logs.append(entry)
        pct = progress_pct if progress_pct is not None else row["progress_pct"]
        conn.execute(
            """
            UPDATE pipeline_runs
            SET logs_json = ?, current_stage = ?, progress_pct = ?
            WHERE id = ?
            """,
            (json.dumps(logs, ensure_ascii=False), stage, pct, run_id),
        )


def update_pipeline_run(
    run_id: int,
    *,
    status: Optional[str] = None,
    current_stage: Optional[str] = None,
    progress_pct: Optional[int] = None,
    conversation_id: Optional[str] = None,
    trend_report: Optional[dict[str, Any]] = None,
    citations: Optional[list[dict[str, str]]] = None,
    error_message: Optional[str] = None,
    completed: bool = False,
    db_path: Optional[Path] = None,
) -> None:
    fields: list[str] = []
    values: list[Any] = []
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if current_stage is not None:
        fields.append("current_stage = ?")
        values.append(current_stage)
    if progress_pct is not None:
        fields.append("progress_pct = ?")
        values.append(progress_pct)
    if conversation_id is not None:
        fields.append("conversation_id = ?")
        values.append(conversation_id)
    if trend_report is not None:
        fields.append("trend_report_json = ?")
        values.append(json.dumps(trend_report, ensure_ascii=False))
    if citations is not None:
        fields.append("citations_json = ?")
        values.append(json.dumps(citations, ensure_ascii=False))
    if error_message is not None:
        fields.append("error_message = ?")
        values.append(error_message)
    if completed:
        fields.append("completed_at = ?")
        values.append(utc_now_iso())

    if not fields:
        return

    values.append(run_id)
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE pipeline_runs SET {', '.join(fields)} WHERE id = ?", values)


def _row_to_run(row: sqlite3.Row, package_count: int = 0) -> dict[str, Any]:
    return {
        "id": row["id"],
        "trigger_type": row["trigger_type"],
        "custom_focus": row["custom_focus"],
        "mode": row["mode"],
        "status": row["status"],
        "current_stage": row["current_stage"],
        "progress_pct": row["progress_pct"],
        "conversation_id": row["conversation_id"] if "conversation_id" in row.keys() else "",
        "trend_report": json.loads(row["trend_report_json"]) if row["trend_report_json"] else None,
        "citations": json.loads(row["citations_json"] or "[]"),
        "logs": json.loads(row["logs_json"] or "[]"),
        "error_message": row["error_message"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
        "package_count": package_count,
    }


def list_pipeline_runs(limit: int = 20, db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT r.*, COUNT(p.id) AS package_count
            FROM pipeline_runs r
            LEFT JOIN workshop_packages p ON p.run_id = r.id
            GROUP BY r.id
            ORDER BY r.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [_row_to_run(row, int(row["package_count"])) for row in rows]


def get_pipeline_run(run_id: int, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT r.*, COUNT(p.id) AS package_count
            FROM pipeline_runs r
            LEFT JOIN workshop_packages p ON p.run_id = r.id
            WHERE r.id = ?
            GROUP BY r.id
            """,
            (run_id,),
        ).fetchone()
        if not row:
            return None
        return _row_to_run(row, int(row["package_count"]))


def create_workshop_package(
    run_id: int,
    workshop: dict[str, Any],
    instagram: dict[str, Any],
    feed_image_url: Optional[str] = None,
    story_image_url: Optional[str] = None,
    guide: Optional[dict[str, Any]] = None,
    db_path: Optional[Path] = None,
) -> int:
    now = utc_now_iso()
    with get_conn(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO workshop_packages (
                run_id, status, workshop_json, instagram_json,
                feed_image_url, story_image_url, guide_json, reviewer_notes, created_at, updated_at
            ) VALUES (?, 'pending_review', ?, ?, ?, ?, ?, '', ?, ?)
            """,
            (
                run_id,
                json.dumps(workshop, ensure_ascii=False),
                json.dumps(instagram, ensure_ascii=False),
                feed_image_url,
                story_image_url,
                json.dumps(guide or {}, ensure_ascii=False),
                now,
                now,
            ),
        )
        return int(cursor.lastrowid)


def _row_to_package(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "run_id": row["run_id"],
        "status": row["status"],
        "workshop": json.loads(row["workshop_json"]),
        "instagram": json.loads(row["instagram_json"]),
        "guide": json.loads(row["guide_json"] or "{}") if "guide_json" in keys else {},
        "feed_image_url": row["feed_image_url"],
        "story_image_url": row["story_image_url"],
        "carousel_urls": json.loads(row["carousel_urls_json"] or "[]") if "carousel_urls_json" in keys else [],
        "poster_image_url": row["poster_image_url"] if "poster_image_url" in keys else None,
        "finance": json.loads(row["finance_json"] or "{}") if "finance_json" in keys else {},
        "reviewer_notes": row["reviewer_notes"],
        "scheduled_publish_at": row["scheduled_publish_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_workshop_packages(
    status: Optional[str] = None,
    run_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM workshop_packages WHERE 1=1"
    params: list[Any] = []
    if status and status != "all":
        query += " AND status = ?"
        params.append(status)
    if run_id is not None:
        query += " AND run_id = ?"
        params.append(run_id)
    query += " ORDER BY id DESC"
    with get_conn(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_package(r) for r in rows]


def get_workshop_package(package_id: int, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM workshop_packages WHERE id = ?", (package_id,)).fetchone()
        return _row_to_package(row) if row else None


def update_workshop_package(
    package_id: int,
    *,
    status: Optional[str] = None,
    workshop: Optional[dict[str, Any]] = None,
    instagram: Optional[dict[str, Any]] = None,
    guide: Optional[dict[str, Any]] = None,
    feed_image_url: Optional[str] = None,
    story_image_url: Optional[str] = None,
    carousel_urls: Optional[list[str]] = None,
    poster_image_url: Optional[str] = None,
    finance: Optional[dict[str, Any]] = None,
    reviewer_notes: Optional[str] = None,
    scheduled_publish_at: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Optional[dict[str, Any]]:
    fields: list[str] = ["updated_at = ?"]
    values: list[Any] = [utc_now_iso()]
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if workshop is not None:
        fields.append("workshop_json = ?")
        values.append(json.dumps(workshop, ensure_ascii=False))
    if instagram is not None:
        fields.append("instagram_json = ?")
        values.append(json.dumps(instagram, ensure_ascii=False))
    if guide is not None:
        fields.append("guide_json = ?")
        values.append(json.dumps(guide, ensure_ascii=False))
    if feed_image_url is not None:
        fields.append("feed_image_url = ?")
        values.append(feed_image_url)
    if story_image_url is not None:
        fields.append("story_image_url = ?")
        values.append(story_image_url)
    if carousel_urls is not None:
        fields.append("carousel_urls_json = ?")
        values.append(json.dumps(carousel_urls, ensure_ascii=False))
    if poster_image_url is not None:
        fields.append("poster_image_url = ?")
        values.append(poster_image_url)
    if finance is not None:
        fields.append("finance_json = ?")
        values.append(json.dumps(finance, ensure_ascii=False))
    if reviewer_notes is not None:
        fields.append("reviewer_notes = ?")
        values.append(reviewer_notes)
    if scheduled_publish_at is not None:
        fields.append("scheduled_publish_at = ?")
        values.append(scheduled_publish_at)

    values.append(package_id)
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE workshop_packages SET {', '.join(fields)} WHERE id = ?", values)
    return get_workshop_package(package_id, db_path=db_path)


def _cleanup_package_media(pkg: dict[str, Any]) -> None:
    urls: list[str] = []
    if pkg.get("feed_image_url"):
        urls.append(pkg["feed_image_url"])
    if pkg.get("story_image_url"):
        urls.append(pkg["story_image_url"])
    if pkg.get("poster_image_url"):
        urls.append(pkg["poster_image_url"])
    urls.extend(pkg.get("carousel_urls") or [])
    for url in urls:
        if isinstance(url, str) and url.startswith("/media/images/"):
            fname = url.replace("/media/images/", "", 1)
            candidate = (IMAGES_DIR / fname).resolve()
            if candidate.parent == IMAGES_DIR.resolve():
                candidate.unlink(missing_ok=True)


def delete_workshop_package(package_id: int, db_path: Optional[Path] = None) -> bool:
    pkg = get_workshop_package(package_id, db_path=db_path)
    if not pkg:
        return False
    _cleanup_package_media(pkg)
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM workshop_packages WHERE id = ?", (package_id,))
        return cur.rowcount > 0


def clear_workshop_packages(status: Optional[str] = None, db_path: Optional[Path] = None) -> int:
    """Delete all packages (or only those matching a specific status) and clean their media files."""
    targets = list_workshop_packages(status=status, db_path=db_path)
    for pkg in targets:
        _cleanup_package_media(pkg)
    with get_conn(db_path) as conn:
        if status and status != "all":
            cur = conn.execute("DELETE FROM workshop_packages WHERE status = ?", (status,))
        else:
            cur = conn.execute("DELETE FROM workshop_packages")
        return int(cur.rowcount)


def get_dashboard_stats(db_path: Optional[Path] = None) -> dict[str, int]:
    with get_conn(db_path) as conn:
        counts = {
            "pending_review": 0,
            "approved": 0,
            "revision_requested": 0,
            "published": 0,
            "archived": 0,
            "total_packages": 0,
            "total_runs": 0,
        }
        for row in conn.execute("SELECT status, COUNT(*) as cnt FROM workshop_packages GROUP BY status"):
            counts[row["status"]] = int(row["cnt"])
            counts["total_packages"] += int(row["cnt"])
        run_row = conn.execute("SELECT COUNT(*) as cnt FROM pipeline_runs").fetchone()
        counts["total_runs"] = int(run_row["cnt"]) if run_row else 0
        return counts


def create_workshop_brief(
    *,
    city_district: str,
    workshop_count: int,
    user_brief: str,
    generate_story_visuals: bool = True,
    db_path: Optional[Path] = None,
) -> dict[str, Any]:
    now = utc_now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO workshop_briefs (
                city_district, workshop_count, user_brief, generate_story_visuals, status, created_at
            ) VALUES (?, ?, ?, ?, 'queued', ?)
            """,
            (city_district.strip(), int(workshop_count), user_brief.strip(), 1 if generate_story_visuals else 0, now),
        )
        brief_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM workshop_briefs WHERE id = ?", (brief_id,)).fetchone()
        return dict(row)


def get_latest_workshop_brief(db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM workshop_briefs ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None


def mark_brief_completed(brief_id: int, db_path: Optional[Path] = None) -> None:
    with get_conn(db_path) as conn:
        conn.execute("UPDATE workshop_briefs SET status = 'completed' WHERE id = ?", (brief_id,))


def _row_to_asset(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "original_filename": row["original_filename"],
        "original_ext": row["original_ext"],
        "original_path": row["original_path"],
        "ready_path": row["ready_path"],
        "ready_url": row["ready_url"],
        "width": int(row["width"]),
        "height": int(row["height"]),
        "palette": json.loads(row["palette_json"] or "[]"),
        "mood_tags": json.loads(row["mood_tags_json"] or "[]") if "mood_tags_json" in keys else [],
        "user_notes": row["user_notes"],
        "ai_idea_notes": row["ai_idea_notes"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_brand_asset(
    *,
    name: str,
    category: str,
    original_filename: str,
    original_ext: str,
    original_path: str,
    ready_path: str,
    ready_url: str,
    width: int,
    height: int,
    palette: list[str],
    mood_tags: Optional[list[str]] = None,
    user_notes: str = "",
    is_active: bool = True,
    db_path: Optional[Path] = None,
) -> dict[str, Any]:
    now = utc_now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO brand_assets (
                name, category, original_filename, original_ext, original_path,
                ready_path, ready_url, width, height, palette_json, mood_tags_json,
                user_notes, ai_idea_notes, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?)
            """,
            (
                name.strip(),
                category,
                original_filename,
                original_ext,
                original_path,
                ready_path,
                ready_url,
                int(width),
                int(height),
                json.dumps(palette, ensure_ascii=False),
                json.dumps(mood_tags or [], ensure_ascii=False),
                user_notes.strip(),
                1 if is_active else 0,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM brand_assets WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return _row_to_asset(row)


def list_brand_assets(
    *,
    category: Optional[str] = None,
    active_only: bool = False,
    db_path: Optional[Path] = None,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM brand_assets WHERE 1=1"
    params: list[Any] = []
    if category and category != "all":
        query += " AND category = ?"
        params.append(category)
    if active_only:
        query += " AND is_active = 1"
    query += " ORDER BY id DESC"
    with get_conn(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_asset(r) for r in rows]


def get_brand_asset(asset_id: int, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM brand_assets WHERE id = ?", (asset_id,)).fetchone()
        return _row_to_asset(row) if row else None


def update_brand_asset(
    asset_id: int,
    *,
    name: Optional[str] = None,
    category: Optional[str] = None,
    mood_tags: Optional[list[str]] = None,
    user_notes: Optional[str] = None,
    ai_idea_notes: Optional[str] = None,
    is_active: Optional[bool] = None,
    db_path: Optional[Path] = None,
) -> Optional[dict[str, Any]]:
    fields: list[str] = ["updated_at = ?"]
    values: list[Any] = [utc_now_iso()]
    if name is not None:
        fields.append("name = ?")
        values.append(name.strip())
    if category is not None:
        fields.append("category = ?")
        values.append(category)
    if mood_tags is not None:
        fields.append("mood_tags_json = ?")
        values.append(json.dumps(mood_tags, ensure_ascii=False))
    if user_notes is not None:
        fields.append("user_notes = ?")
        values.append(user_notes)
    if ai_idea_notes is not None:
        fields.append("ai_idea_notes = ?")
        values.append(ai_idea_notes)
    if is_active is not None:
        fields.append("is_active = ?")
        values.append(1 if is_active else 0)
    values.append(asset_id)
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE brand_assets SET {', '.join(fields)} WHERE id = ?", values)
    return get_brand_asset(asset_id, db_path=db_path)


def delete_brand_asset(asset_id: int, db_path: Optional[Path] = None) -> bool:
    asset = get_brand_asset(asset_id, db_path=db_path)
    if not asset:
        return False
    for p_str in (asset.get("original_path"), asset.get("ready_path")):
        if p_str:
            Path(p_str).unlink(missing_ok=True)
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM brand_assets WHERE id = ?", (asset_id,))
        return cur.rowcount > 0

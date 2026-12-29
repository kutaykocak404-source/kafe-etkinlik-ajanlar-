"""Weekly autonomous scheduler powered by APScheduler."""

from __future__ import annotations

import os
from typing import Optional
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.agents.orchestrator import orchestrator
from app.database import get_settings
from app.schemas import CafeSettings

JOB_ID = "weekly_atelier_workshop_cycle"
TIMEZONE_NAME = os.getenv("ATELIER_TIMEZONE", "Europe/Istanbul")


class WeeklyAutonomousScheduler:
    def __init__(self) -> None:
        try:
            tz = ZoneInfo(TIMEZONE_NAME)
        except Exception:
            tz = None
        self.scheduler = AsyncIOScheduler(timezone=tz)
        self._started = False

    def start(self) -> None:
        if not self._started:
            self.scheduler.start()
            self._started = True
        self.sync_with_settings(get_settings())

    def shutdown(self) -> None:
        if self._started:
            self.scheduler.shutdown(wait=False)
            self._started = False

    async def _scheduled_job(self) -> None:
        if orchestrator.is_running():
            return
        await orchestrator.run_cycle_sync(trigger_type="scheduled")

    def sync_with_settings(self, settings: CafeSettings) -> None:
        if not self._started:
            return
        existing = self.scheduler.get_job(JOB_ID)
        if existing:
            self.scheduler.remove_job(JOB_ID)

        if not settings.schedule_enabled:
            return

        trigger = CronTrigger(
            day_of_week=settings.schedule_day,
            hour=max(0, min(23, settings.schedule_hour)),
            minute=max(0, min(59, settings.schedule_minute)),
            timezone=self.scheduler.timezone,
        )
        self.scheduler.add_job(
            self._scheduled_job,
            trigger=trigger,
            id=JOB_ID,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )

    def get_status(self) -> dict[str, Optional[str] | bool]:
        settings = get_settings()
        job = self.scheduler.get_job(JOB_ID) if self._started else None
        next_run = job.next_run_time.isoformat() if (job and job.next_run_time) else None
        return {
            "enabled": settings.schedule_enabled,
            "day": settings.schedule_day,
            "hour": f"{settings.schedule_hour:02d}:{settings.schedule_minute:02d}",
            "timezone": TIMEZONE_NAME,
            "next_run_at": next_run,
        }


weekly_scheduler = WeeklyAutonomousScheduler()

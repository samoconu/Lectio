from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import public_router, router, run_moodle_sync
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.domains.notifications.service import (
    check_and_send_deadline_reminders,
    check_and_send_morning_brief,
)

logger = logging.getLogger(__name__)


def _scheduled_sync_job() -> None:
    db = SessionLocal()
    try:
        run = run_moodle_sync(db, download_files=False)
        logger.info("Scheduled Moodle sync finished with status=%s", run.status)
    except Exception:
        logger.exception("Scheduled Moodle sync failed unexpectedly")
    finally:
        db.close()


def _notification_tick_job() -> None:
    db = SessionLocal()
    try:
        sent = check_and_send_deadline_reminders(db)
        brief = check_and_send_morning_brief(db)
        if sent or brief:
            logger.info("Notification tick sent reminders=%d morning_brief=%s", sent, brief)
    except Exception:
        logger.exception("Notification tick job failed unexpectedly")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    scheduler: BackgroundScheduler | None = None
    if settings.sync_interval_minutes > 0:
        scheduler = BackgroundScheduler()
        if settings.resolved_moodle_token:
            scheduler.add_job(
                _scheduled_sync_job,
                trigger="interval",
                minutes=settings.sync_interval_minutes,
                id="moodle_periodic_sync",
                replace_existing=True,
            )
            logger.info("Started Moodle periodic sync every %d minute(s)", settings.sync_interval_minutes)
        scheduler.add_job(
            _notification_tick_job,
            trigger="interval",
            minutes=15,
            id="lectio_notification_tick",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Started proactive notification scheduler (every 15 min)")
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Lectio API",
        version="0.1.0",
        description="Personal AI Academic Assistant Backend",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(public_router)
    app.include_router(router)
    return app


app = create_app()

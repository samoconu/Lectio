from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import public_router, router, run_moodle_sync
from app.core.config import get_settings
from app.core.db import SessionLocal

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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    scheduler: BackgroundScheduler | None = None
    if settings.resolved_moodle_token and settings.sync_interval_minutes > 0:
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            _scheduled_sync_job,
            trigger="interval",
            minutes=settings.sync_interval_minutes,
            id="moodle_periodic_sync",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Started Moodle periodic sync every %d minute(s)", settings.sync_interval_minutes)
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

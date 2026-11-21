from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pymongo.database import Database

from app.config import Settings, load_settings, local_mongo_uri
from app.database.mongo import create_client, ensure_indexes
from app.errors import install_error_handlers
from app.repositories import ai_repository
from app.auth.rate_limit import LoginRateLimiter
from app.routes import (
    admin_assessments,
    admin_classifiers,
    admin_map,
    admin_mobile,
    admin_overview,
    admin_trees,
    admin_users,
    ai,
    auth,
    download,
    health,
    leaf_assessments,
    trees,
    uploads,
)
from app.routes import local_model_console
from app.services import dataset_archive
from app.services.seed import seed_dev_admin
from app.web import install_web

logger = logging.getLogger("geo_tree")


def _create_ai_service(db: Database, settings: Settings, feature_extractor: Any) -> Any:
    # Imported lazily: servers with AI_ENABLED=false never need NumPy, Pillow or PyTorch.
    from app.ai.features import Dinov2FeatureExtractor
    from app.ai.service import AiService

    extractor = feature_extractor or Dinov2FeatureExtractor(settings.ai)
    service = AiService(db, settings.ai, extractor, settings.max_image_bytes)
    service.start(seed_default_classes=settings.is_development)
    logger.info(
        "AI enabled: %s, image %dpx, device=%s, data %s",
        settings.ai.model_name, settings.ai.image_size, settings.ai.device, settings.ai.data_dir,
    )
    return service


def create_app(settings: Settings | None = None, database: Database | None = None, feature_extractor: Any = None) -> FastAPI:
    """Build the app. Tests pass an isolated ``database`` (and a fake ``feature_extractor``);
    otherwise MongoDB is opened from settings and DINOv2 is loaded when AI is enabled."""
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        client = None
        db = database
        if db is None:
            client = create_client(settings.mongo_uri)
            db = client[settings.mongo_database]
        settings.tree_image_dir.mkdir(parents=True, exist_ok=True)
        ensure_indexes(db)
        seed_dev_admin(db, settings)
        dataset_archive.fail_interrupted(db)
        app.state.db = db
        app.state.settings = settings
        if settings.local_model_console_enabled and settings.ai.enabled and local_mongo_uri(settings.mongo_uri):
            # Reserve one model version sequence across the legacy AI registry and local console
            # before either training worker can claim its first new version.
            console_db = db.client[settings.local_model_console_database]
            highest_source = db.ai_models.find_one({}, {"model_version": True}, sort=[("model_version", -1)]) or {}
            highest_console = console_db.console_models.find_one({}, {"version": True}, sort=[("version", -1)]) or {}
            highest = max(int(highest_source.get("model_version", 0)), int(highest_console.get("version", 0)))
            db.counters.update_one({"_id": ai_repository.MODEL_VERSION}, {"$max": {"value": highest}}, upsert=True)
        app.state.ai = _create_ai_service(db, settings, feature_extractor) if settings.ai.enabled else None
        app.state.local_model_console = None
        if settings.local_model_console_enabled and settings.ai.enabled:
            # Import the optional AI stack only on explicitly enabled local services. Render's
            # production API has no NumPy/Pillow/PyTorch dependency and never mounts this router.
            from app.local_model_console import LocalModelConsole
            if local_mongo_uri(settings.mongo_uri):
                console_db = db.client[settings.local_model_console_database]
                data_dir = settings.local_model_console_data_dir or (settings.ai.data_dir / "local_console")
                console = LocalModelConsole(db=console_db, source_db=db, settings=settings.ai,
                                            extractor=app.state.ai.extractor, data_dir=data_dir,
                                            bundled_model_dir=settings.bundled_model_dir,
                                            max_image_bytes=settings.max_image_bytes,
                                            code_revision=settings.code_revision,
                                            apk_builder_url=settings.apk_builder_url,
                                            release_signer_sha256=settings.release_signer_sha256)
                console.start()
                app.state.local_model_console = console
                if app.state.ai is not None:
                    app.state.ai.model_registry_sync = console.sync_source_models
                logger.info("Local model console enabled in Mongo database %s", settings.local_model_console_database)
            else:
                logger.warning("Local model console disabled: MONGO_URI is not a loopback/Compose-local Mongo URI.")
        elif settings.local_model_console_enabled:
            logger.warning("Local model console disabled: it requires AI_ENABLED=true and a loopback/Compose-local MONGO_URI.")
        logger.info("GEO Tree API ready (environment=%s, database=%s)", settings.environment, db.name)
        yield
        if app.state.local_model_console is not None:
            app.state.local_model_console.stop()
        if app.state.ai is not None:
            app.state.ai.stop()
        if client is not None:
            client.close()

    app = FastAPI(title="GEO Tree API", version="0.4.0", lifespan=lifespan)
    app.state.login_limiter = LoginRateLimiter(settings.login_max_failures, settings.login_window_seconds)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(trees.router)
    app.include_router(leaf_assessments.router)
    app.include_router(uploads.router)
    app.include_router(download.router)
    app.include_router(admin_classifiers.router)
    app.include_router(ai.router)
    app.include_router(admin_overview.router)
    app.include_router(admin_users.router)
    app.include_router(admin_trees.router)
    app.include_router(admin_assessments.router)
    app.include_router(admin_map.router)
    app.include_router(admin_mobile.router)
    if settings.local_model_console_enabled and settings.ai.enabled and local_mongo_uri(settings.mongo_uri):
        # Register before the web fallback, which otherwise captures this route as an unknown API.
        app.include_router(local_model_console.router)
    # Last: the web administration's catch-all never shadows an API route.
    install_web(app, settings.web_dist_dir)
    return app

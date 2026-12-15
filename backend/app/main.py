from __future__ import annotations

import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pymongo.database import Database

from app.core.config import Settings, load_settings, local_mongo_uri
from app.core.errors import install_error_handlers
from app.core.auth.rate_limit import LoginRateLimiter
from app.database.mongo import create_client, ensure_indexes
from app.modules.activity_logs import routes as activity_logs
from app.modules.assessment_history import routes as assessment_history
from app.modules.assessment_reports import routes as assessment_reports
from app.modules.assessment_results import admin_routes as assessment_admin, routes as assessment_results
from app.modules.backup_restore import routes as backup_restore
from app.modules.field_notes_maintenance import routes as field_notes_maintenance
from app.modules.notifications_reminders import routes as notifications_reminders
from app.modules.offline_data_transfer import routes as offline_data_transfer
from app.modules.offline_data_transfer import service as data_transfer_service
from app.modules.interactive_map import routes as interactive_map
from app.modules.leaf_assessment import routes as leaf_assessment
from app.modules.map_filtering import condition_style_repository, routes as map_filtering
from app.modules.tree_photo_documentation import routes as tree_photo_documentation
from app.modules.tree_registration import admin_routes as tree_admin, routes as tree_registration
from app.modules.user_access import routes as user_access, users as user_management
from app.repositories import ai_repository
# Platform (Vane) administration routes: model training, mobile releases, dashboard and APK hosting.
from app.routes import admin_classifiers, admin_mobile, admin_overview, download, health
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
        data_transfer_service.recover_interrupted_imports(db)
        data_transfer_service.cleanup_expired_stages(db)
        async def expire_transfer_stages() -> None:
            while True:
                await asyncio.sleep(300)
                try:
                    data_transfer_service.cleanup_expired_stages(db)
                except Exception:
                    logger.exception("Could not clean expired offline data-transfer stages")
        transfer_stage_cleanup = asyncio.create_task(expire_transfer_stages())
        condition_style_repository.seed(db)  # the three fixed leaf conditions; never overwrites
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
        transfer_stage_cleanup.cancel()
        try:
            await transfer_stage_cleanup
        except asyncio.CancelledError:
            pass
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
    # Module 3.4.1 User Access: sign-in and account management.
    app.include_router(user_access.router)
    # Module 3.4.2 Tamarind Tree Registration and Geotagging.
    app.include_router(tree_registration.router)
    # Module 3.4.8 Assessment History and Progress Tracking.
    app.include_router(assessment_history.router)
    # Module 3.4.7 Tamarind Tree Photo Documentation (authenticated image delivery).
    app.include_router(tree_photo_documentation.router)
    app.include_router(download.router)
    app.include_router(admin_classifiers.router)
    # Module 3.4.4 Image-Based Tamarind Leaf Assessment.
    app.include_router(leaf_assessment.router)
    app.include_router(admin_overview.router)
    # Module 3.4.6 System Activity Log.
    app.include_router(activity_logs.router)
    # Module 3.4.1 User Access: account administration.
    app.include_router(user_management.router)
    # Module 3.4.2 Tamarind Tree Registration: web tree records and general tags.
    app.include_router(tree_admin.router)
    # Module 3.4.5 Assessment Result and Record.
    app.include_router(assessment_results.router)
    app.include_router(assessment_admin.router)
    # Modules 3.4.11 and 3.4.14: selected data transfer and historical reports.
    app.include_router(offline_data_transfer.router)
    app.include_router(assessment_reports.router)
    # Module 3.4.3 Interactive Tamarind Map.
    app.include_router(interactive_map.router)
    # Module 3.4.9 Map Filtering and Layer Controls.
    app.include_router(map_filtering.router)
    app.include_router(admin_mobile.router)
    # Module 3.4.12 Backup and Restore (Super Admin only).
    app.include_router(backup_restore.router)
    # Module 3.4.16 Field notes and maintenance checklists.
    app.include_router(field_notes_maintenance.router)
    # Module 3.4.17 Notifications and reminders.
    app.include_router(notifications_reminders.router)
    if settings.local_model_console_enabled and settings.ai.enabled and local_mongo_uri(settings.mongo_uri):
        # Register before the web fallback, which otherwise captures this route as an unknown API.
        app.include_router(local_model_console.router)
    # Last: the web administration's catch-all never shadows an API route.
    install_web(app, settings.web_dist_dir)
    return app

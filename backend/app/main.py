from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.dependency_health import start_dependency_health_task, stop_dependency_health_task
from app.core.exceptions import SceneMapError
from app.core.health.dependencies import run_startup_dependency_checks
from app.core.logging import configure_logging, logger
from app.core.request_context import current_request_id, reset_request_id, set_request_id
from app.core.responses import api_response
from app.core.runtime_instance import start_runtime_instance_task, stop_runtime_instance_task
from app.routers import auth, health, session
from app.routers import v1
from app.services.file_asset_cleanup import (
    start_file_asset_cleanup_task,
    stop_file_asset_cleanup_task,
)
from app.services.import_job.cleanup import (
    start_import_job_item_cleanup_task,
    stop_import_job_item_cleanup_task,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime_instance_task = None
    health_task = None
    import_job_item_cleanup_task = None
    file_asset_cleanup_task = None
    startup_completed = False
    try:
        logger.bind(service=settings.scene_map_process_name).info("service startup started")
        try:
            run_startup_dependency_checks()
        except Exception:
            logger.bind(service=settings.scene_map_process_name).exception(
                "service startup failed; service startup aborted"
            )
            raise
        runtime_instance_task = await start_runtime_instance_task()
        health_task = await start_dependency_health_task()
        import_job_item_cleanup_task = await start_import_job_item_cleanup_task()
        file_asset_cleanup_task = await start_file_asset_cleanup_task()
        startup_completed = True
        logger.bind(service=settings.scene_map_process_name).success("service startup completed")
        yield
        logger.bind(service=settings.scene_map_process_name).info("service shutdown requested")
    except Exception:
        if startup_completed:
            logger.bind(service=settings.scene_map_process_name).exception("service lifecycle failed")
        raise
    finally:
        if (
            startup_completed
            or runtime_instance_task is not None
            or health_task is not None
            or import_job_item_cleanup_task is not None
            or file_asset_cleanup_task is not None
        ):
            logger.bind(service=settings.scene_map_process_name).info(
                "service shutdown cleanup started"
            )
            await stop_file_asset_cleanup_task(file_asset_cleanup_task)
            await stop_import_job_item_cleanup_task(import_job_item_cleanup_task)
            await stop_dependency_health_task(health_task)
            await stop_runtime_instance_task(runtime_instance_task)
            logger.bind(service=settings.scene_map_process_name).success(
                "service shutdown completed"
            )


async def request_id_middleware(request: Request, call_next):
    incoming_request_id = request.headers.get("x-request-id") or request.headers.get("x-correlation-id")
    token = set_request_id(incoming_request_id)
    try:
        response = await call_next(request)
        response.headers["x-request-id"] = current_request_id()
        return response
    finally:
        reset_request_id(token)


def create_app() -> FastAPI:
    configure_logging()
    logger.bind(service=settings.scene_map_process_name).info("scene map api initializing")
    logger.bind(
        component="file_upload",
        max_size=settings.file_upload_max_size,
    ).warning(
        "文件上传最大大小配置为 {}；请确认测试/生产统一网关、Nginx 或 Ingress "
        "的请求体大小限制不小于该值，否则上传会在进入后端前失败。",
        settings.file_upload_max_size,
    )
    app = FastAPI(
        title="Scene Map Platform API",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_id_middleware)
    app.add_exception_handler(SceneMapError, scene_map_error_handler)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api/auth")
    app.include_router(auth.center_router, prefix="/api")
    app.include_router(session.router, prefix="/api")
    app.include_router(v1.router, prefix="/api/v1")
    return app


async def scene_map_error_handler(request: Request, exc: SceneMapError) -> JSONResponse:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    client_ip = forwarded_for
    if not client_ip and request.client is not None:
        client_ip = request.client.host
    logger.bind(
        code=exc.code,
        message=exc.message,
        data=exc.data,
        method=request.method,
        path=request.url.path,
        query=str(request.url.query),
        status_code=exc.status_code,
        request_id=current_request_id(),
        client_ip=client_ip,
    ).warning("scene map business error")
    return JSONResponse(
        status_code=exc.status_code,
        content=api_response(data=exc.data, code=exc.code, message=exc.message),
    )


app = create_app()

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.datasource_health import start_datasource_health_task, stop_datasource_health_task
from app.core.exceptions import SceneMapError
from app.core.logging import configure_logging, logger
from app.core.responses import api_response
from app.core.runtime_instance import start_runtime_instance_task, stop_runtime_instance_task
from app.routers import auth, health, session
from app.routers import v1


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime_instance_task = await start_runtime_instance_task()
    health_task = await start_datasource_health_task()
    try:
        yield
    finally:
        await stop_datasource_health_task(health_task)
        await stop_runtime_instance_task(runtime_instance_task)


def create_app() -> FastAPI:
    configure_logging()
    logger.bind(service=settings.scene_map_process_name).info("scene map api initializing")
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
    app.add_exception_handler(SceneMapError, scene_map_error_handler)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api/auth")
    app.include_router(auth.center_router, prefix="/api")
    app.include_router(session.router, prefix="/api")
    app.include_router(v1.router, prefix="/api/v1")
    return app


async def scene_map_error_handler(request: Request, exc: SceneMapError) -> JSONResponse:
    logger.bind(
        code=exc.code,
        path=request.url.path,
        status_code=exc.status_code,
    ).warning("scene map business error")
    return JSONResponse(
        status_code=exc.status_code,
        content=api_response(data=exc.data, code=exc.code, message=exc.message),
    )


app = create_app()

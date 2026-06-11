from __future__ import annotations

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.dependency_health import start_dependency_health_task, stop_dependency_health_task
from app.core.exceptions import SceneMapError
from app.core.health.dependencies import run_startup_dependency_checks
from app.core.logging import configure_logging, logger, redact_log_value, redact_query_string
from app.core.request_context import current_request_id, reset_request_id, set_request_id
from app.core.responses import api_response
from app.core.runtime_instance import start_runtime_instance_task, stop_runtime_instance_task
from app.core.session_store import session_store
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

DEFAULT_SLOW_REQUEST_THRESHOLD_MS = 1000.0
FILE_CONTENT_SLOW_REQUEST_THRESHOLD_MS = 3000.0
ACCESS_LOG_SKIP_PREFIXES = ("/api/health",)
IMPORT_JOB_DETAIL_PREFIX = "/api/v1/import-jobs/"


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime_instance_task = None
    health_task = None
    import_job_item_cleanup_task = None
    file_asset_cleanup_task = None
    startup_completed = False
    try:
        logger.bind(service=settings.scene_map_process_name).info("后端服务启动流程开始")
        try:
            run_startup_dependency_checks()
        except Exception:
            logger.bind(service=settings.scene_map_process_name).exception(
                "后端服务启动失败，启动流程已中断"
            )
            raise
        runtime_instance_task = await start_runtime_instance_task()
        health_task = await start_dependency_health_task()
        import_job_item_cleanup_task = await start_import_job_item_cleanup_task()
        file_asset_cleanup_task = await start_file_asset_cleanup_task()
        startup_completed = True
        logger.bind(service=settings.scene_map_process_name).success("后端服务启动完成")
        yield
        logger.bind(service=settings.scene_map_process_name).info("收到后端服务关闭请求")
    except Exception:
        if startup_completed:
            logger.bind(service=settings.scene_map_process_name).exception("后端服务生命周期异常")
        raise
    finally:
        if (
            startup_completed
            or runtime_instance_task is not None
            or health_task is not None
            or import_job_item_cleanup_task is not None
            or file_asset_cleanup_task is not None
        ):
            logger.bind(service=settings.scene_map_process_name).info("后端服务关闭清理开始")
            await stop_file_asset_cleanup_task(file_asset_cleanup_task)
            await stop_import_job_item_cleanup_task(import_job_item_cleanup_task)
            await stop_dependency_health_task(health_task)
            await stop_runtime_instance_task(runtime_instance_task)
            logger.bind(service=settings.scene_map_process_name).success("后端服务关闭完成")


async def request_logging_middleware(request: Request, call_next):
    incoming_request_id = request.headers.get("x-request-id") or request.headers.get(
        "x-correlation-id"
    )
    token = set_request_id(incoming_request_id)
    request.state.actor_log_extra = _actor_log_extra(request)
    started_at = perf_counter()
    status_code = 500
    response = None
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["x-request-id"] = current_request_id()
        return response
    except Exception as exc:
        _log_request(
            request,
            status_code=status_code,
            duration_ms=_duration_ms(started_at),
            result="exception",
            exception_type=type(exc).__name__,
        ).exception("接口请求处理异常")
        raise
    finally:
        if response is not None and _should_log_access(request):
            _write_access_log(
                request,
                status_code=status_code,
                duration_ms=_duration_ms(started_at),
            )
        reset_request_id(token)


def create_app() -> FastAPI:
    configure_logging()
    logger.bind(service=settings.scene_map_process_name).info("场景地图 API 初始化开始")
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
    app.middleware("http")(request_logging_middleware)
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
        message=exc.message,
        data=redact_log_value(exc.data),
        method=request.method,
        path=request.url.path,
        query=redact_query_string(str(request.url.query)),
        status_code=exc.status_code,
        request_id=current_request_id(),
        client_ip=_client_ip(request),
    ).warning("接口业务异常")
    return JSONResponse(
        status_code=exc.status_code,
        content=api_response(data=exc.data, code=exc.code, message=exc.message),
    )


def _write_access_log(request: Request, *, status_code: int, duration_ms: float) -> None:
    result = "success" if status_code < 400 else "failed"
    slow = duration_ms >= _slow_request_threshold_ms(request)
    event = _log_request(
        request,
        status_code=status_code,
        duration_ms=duration_ms,
        result=result,
        slow=slow,
    )
    if status_code >= 500:
        event.error("接口请求完成，服务端返回异常状态")
        return
    if slow:
        event.warning("接口请求完成，但耗时较长")
        return
    if _should_debug_access_log(request, status_code=status_code):
        event.debug("接口请求完成")
        return
    event.info("接口请求完成")


def _log_request(
    request: Request,
    *,
    status_code: int,
    duration_ms: float,
    result: str,
    exception_type: str = "",
    slow: bool = False,
):
    return logger.bind(
        component="http_request",
        action="handle_request",
        result=result,
        request_id=current_request_id(),
        method=request.method,
        path=request.url.path,
        query=redact_query_string(str(request.url.query)),
        status_code=status_code,
        duration_ms=duration_ms,
        slow=slow,
        client_ip=_client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
        content_length=request.headers.get("content-length", ""),
        exception_type=exception_type,
        **_actor_log_extra(request),
    )


def _actor_log_extra(request: Request) -> dict:
    cached_extra = getattr(request.state, "actor_log_extra", None)
    if isinstance(cached_extra, dict):
        return cached_extra
    snapshot = session_store.get(request.cookies.get(settings.session_cookie_name))
    if snapshot is None or not snapshot.authenticated:
        return {"actor_id": "", "actor_name": "", "role_codes": []}
    user = snapshot.user
    actor_id = str(
        user.get("uid") or user.get("user_uid") or user.get("user_id") or user.get("id") or ""
    ).strip()
    actor_name = str(
        user.get("display_name") or user.get("real_name") or user.get("name") or actor_id
    ).strip()
    role_codes = [
        str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
        for item in snapshot.roles
        if str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
    ]
    return {"actor_id": actor_id, "actor_name": actor_name, "role_codes": role_codes}


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    if forwarded_for:
        return forwarded_for
    return request.client.host if request.client is not None else ""


def _duration_ms(started_at: float) -> float:
    return round((perf_counter() - started_at) * 1000, 2)


def _should_log_access(request: Request) -> bool:
    path = request.url.path
    return not any(path.startswith(prefix) for prefix in ACCESS_LOG_SKIP_PREFIXES)


def _slow_request_threshold_ms(request: Request) -> float:
    path = request.url.path
    if request.method == "GET" and path.startswith("/api/v1/files/") and path.endswith("/content"):
        return FILE_CONTENT_SLOW_REQUEST_THRESHOLD_MS
    return DEFAULT_SLOW_REQUEST_THRESHOLD_MS


def _should_debug_access_log(request: Request, *, status_code: int) -> bool:
    if status_code >= 400 or request.method != "GET":
        return False
    return request.url.path.startswith(IMPORT_JOB_DETAIL_PREFIX)


app = create_app()

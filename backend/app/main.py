import os
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI

from app.access import require_caller
from app.browse import router as browse_router
from app.health import APP_VERSION
from app.health import router as health_router
from app.indexing import router as indexing_router
from app.ui import UiFiles, UiMount
from db import initialize
from library import drives


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    drives()
    initialize()
    yield


def create_app(
    extra_protected_routers: Sequence[APIRouter] = (),
) -> FastAPI:
    app = FastAPI(
        title="pi-gallery",
        version=APP_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    # The health check is public.
    app.include_router(health_router)

    # Every other route goes through the access check.
    protected = APIRouter(dependencies=[Depends(require_caller)])
    protected.include_router(browse_router)
    protected.include_router(indexing_router)
    for router in extra_protected_routers:
        protected.include_router(router)
    app.include_router(protected)

    # The built UI takes every path outside /api.
    ui_dir = os.environ.get("PI_GALLERY_UI_DIR")
    if ui_dir:
        ui = UiFiles(directory=ui_dir, html=True)
        app.router.routes.append(UiMount("/", app=ui))
    return app

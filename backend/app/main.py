from collections.abc import Sequence

from fastapi import APIRouter, Depends, FastAPI
from fastapi.params import Depends as DependsParam
from fastapi.routing import APIRoute

from app.access import require_caller
from app.health import router as health_router


def add_routes(
    app: FastAPI, router: APIRouter, dependencies: Sequence[DependsParam] = ()
) -> None:
    """Add a router's routes to the app one by one. include_router keeps a router
    as a single lazy entry in app.routes, and the access-control test needs to see
    each route."""
    for route in router.routes:
        assert isinstance(route, APIRoute)
        app.add_api_route(
            route.path,
            route.endpoint,
            methods=list(route.methods or ()),
            name=route.name,
            response_model=route.response_model,
            status_code=route.status_code,
            tags=route.tags,
            dependencies=[*dependencies, *route.dependencies],
        )


def create_app(
    extra_protected_routers: Sequence[APIRouter] = (),
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    # Public routes, listed in app.access.PUBLIC_ROUTES.
    add_routes(app, health_router)

    # Every other route goes through the access check.
    for router in extra_protected_routers:
        add_routes(app, router, [Depends(require_caller)])
    return app

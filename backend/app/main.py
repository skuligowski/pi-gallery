from collections.abc import Sequence

from fastapi import APIRouter, Depends, FastAPI
from fastapi.datastructures import DefaultPlaceholder
from fastapi.routing import APIRoute

from app.access import require_caller
from app.health import APP_VERSION
from app.health import router as health_router


def add_routes(app: FastAPI, router: APIRouter, *, public: bool = False) -> None:
    """Add a router's routes to the app one by one. A route goes through the access
    check unless the caller says it is public. include_router keeps a router as a
    single entry in app.routes, and the access-control test needs to see each route.

    callbacks and strict_content_type are not copied: add_api_route does not take
    them.

    Only plain API routes are copied. Nested routers and mounts raise a TypeError. A
    router with its own lifespan, on_startup or on_shutdown handlers raises a
    ValueError, because they would be dropped without a word."""
    if (
        type(router.lifespan_context) is not type(APIRouter().lifespan_context)
        or router.on_startup
        or router.on_shutdown
    ):
        raise ValueError(
            "add_routes does not support routers with lifespan, on_startup or "
            "on_shutdown handlers: they would be dropped"
        )
    for route in router.routes:
        if not isinstance(route, APIRoute):
            raise TypeError(
                f"add_routes copies only API routes; {route!r} is not one "
                "(nested routers and mounts are not supported)"
            )
        unique_id = route.generate_unique_id_function
        if isinstance(unique_id, DefaultPlaceholder):
            unique_id = unique_id.value
        app.add_api_route(
            route.path,
            route.endpoint,
            response_model=route.response_model,
            status_code=route.status_code,
            tags=route.tags,
            dependencies=[
                *([] if public else [Depends(require_caller)]),
                *route.dependencies,
            ],
            summary=route.summary,
            description=route.description,
            response_description=route.response_description,
            responses=route.responses,
            deprecated=route.deprecated,
            methods=list(route.methods or ()),
            operation_id=route.operation_id,
            response_model_include=route.response_model_include,
            response_model_exclude=route.response_model_exclude,
            response_model_by_alias=route.response_model_by_alias,
            response_model_exclude_unset=route.response_model_exclude_unset,
            response_model_exclude_defaults=route.response_model_exclude_defaults,
            response_model_exclude_none=route.response_model_exclude_none,
            include_in_schema=route.include_in_schema,
            response_class=route.response_class,
            name=route.name,
            openapi_extra=route.openapi_extra,
            generate_unique_id_function=unique_id,
        )


def create_app(
    extra_protected_routers: Sequence[APIRouter] = (),
) -> FastAPI:
    app = FastAPI(
        title="pi-gallery",
        version=APP_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    # Public routes, listed in app.access.PUBLIC_ROUTES.
    add_routes(app, health_router, public=True)

    # Every other route goes through the access check.
    for router in extra_protected_routers:
        add_routes(app, router)
    return app

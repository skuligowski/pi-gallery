from collections.abc import Sequence

from fastapi import APIRouter, FastAPI


def create_app(
    extra_protected_routers: Sequence[APIRouter] = (),
) -> FastAPI:
    raise NotImplementedError

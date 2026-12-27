from enum import Enum
from importlib.metadata import version

from fastapi import APIRouter

from app.api_model import ApiModel


class HealthStatus(Enum):
    OK = "ok"


class Health(ApiModel):
    status: HealthStatus
    version: str


APP_VERSION = version("pi-gallery")

router = APIRouter()


@router.get("/api/health")
def get_health() -> Health:
    return Health(status=HealthStatus.OK, version=APP_VERSION)

from enum import Enum

from pydantic import BaseModel


class HealthStatus(Enum):
    OK = "ok"


class Health(BaseModel):
    status: HealthStatus
    version: str

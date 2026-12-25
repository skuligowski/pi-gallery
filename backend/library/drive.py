"""The drives configured in PI_GALLERY_DRIVES."""

import os
from pathlib import Path
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationError,
)
from pydantic_core import ErrorDetails


def _absolute(path: Path) -> Path:
    if not path.is_absolute():
        raise ValueError(f"{str(path)!r} must be absolute")
    return path


class Drive(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,32}$")]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    path: Annotated[Path, AfterValidator(_absolute)]


def _unique(drives: list[Drive]) -> list[Drive]:
    ids = [drive.id for drive in drives]
    for drive_id in ids:
        if ids.count(drive_id) > 1:
            raise ValueError(f"drive id {drive_id!r} is repeated")
    return drives


_DRIVES = TypeAdapter(
    Annotated[list[Drive], Field(min_length=1), AfterValidator(_unique)]
)


def drives() -> list[Drive]:
    """Read PI_GALLERY_DRIVES; raise RuntimeError naming the problem."""
    raw = os.environ.get("PI_GALLERY_DRIVES")
    if not raw:
        raise RuntimeError("PI_GALLERY_DRIVES must list the drives as JSON")
    try:
        return _DRIVES.validate_json(raw)
    except ValidationError as error:
        problems = "; ".join(_describe(problem) for problem in error.errors())
        raise RuntimeError(f"PI_GALLERY_DRIVES: {problems}") from error


def _describe(problem: ErrorDetails) -> str:
    """One short line per problem, e.g. "drive 1 id: String should match ..."."""
    match problem["loc"]:
        case (int(index), *fields):
            where = " ".join([f"drive {index + 1}", *map(str, fields)])
            return f"{where}: {problem['msg']}"
        case _:
            return problem["msg"]

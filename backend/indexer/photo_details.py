"""Reads when, where and how a photo was taken; used only by process_photo."""

import math
from datetime import datetime
from typing import Any

from PIL import ExifTags, Image


def read_details(image: Image.Image) -> tuple[str | None, dict[str, Any]]:
    """Date taken and the other details of an opened photo. A detail that is missing
    or makes no sense is None. Call it before the photo is read at a reduced size."""
    try:
        main = image.getexif()
    except Exception:  # broken camera data raises almost anything
        main = Image.Exif()
    camera = _section(main, ExifTags.IFD.Exif)
    gps = _section(main, ExifTags.IFD.GPSInfo)
    width, height = image.size
    if main.get(ExifTags.Base.Orientation) in (5, 6, 7, 8):  # lies on its side
        width, height = height, width
    latitude = _degrees(gps, ExifTags.GPS.GPSLatitude, {"N": 1, "S": -1}, 90)
    longitude = _degrees(gps, ExifTags.GPS.GPSLongitude, {"E": 1, "W": -1}, 180)
    if latitude is None or longitude is None:
        latitude = longitude = None
    return _date(camera.get(ExifTags.Base.DateTimeOriginal)), {
        "width": width,
        "height": height,
        "camera": _camera_name(
            _text(main.get(ExifTags.Base.Make)), _text(main.get(ExifTags.Base.Model))
        ),
        "exposure_seconds": _positive(camera.get(ExifTags.Base.ExposureTime)),
        "aperture": _positive(camera.get(ExifTags.Base.FNumber)),
        "iso": _positive(camera.get(ExifTags.Base.ISOSpeedRatings)),
        "focal_length_mm": _positive(camera.get(ExifTags.Base.FocalLength)),
        "latitude": latitude,
        "longitude": longitude,
    }


def _section(exif: Image.Exif, section: ExifTags.IFD) -> dict[int, Any]:
    try:
        return exif.get_ifd(section)
    except Exception:  # broken camera data raises almost anything
        return {}


def _text(value: object) -> str:
    return value.strip("\0 ") if isinstance(value, str) else ""


def _camera_name(make: str, model: str) -> str | None:
    """Many models already start with the maker: NIKON CORPORATION, NIKON D90."""
    if make and not model.lower().startswith(make.split()[0].lower()):
        model = f"{make} {model}".strip()
    return model or None


def _date(value: object) -> str | None:
    try:
        return datetime.strptime(_text(value), "%Y:%m:%d %H:%M:%S").isoformat()
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except TypeError, ValueError, ArithmeticError:
        return None
    return number if math.isfinite(number) else None


def _positive(value: Any) -> float | None:
    if isinstance(value, tuple) and value:  # some cameras repeat the ISO
        value = value[0]  # pyright: ignore[reportUnknownVariableType]
    number = _number(value)
    return round(number, 6) if number and number > 0 else None


def _degrees(
    gps: dict[int, Any], tag: int, signs: dict[str, int], limit: int
) -> float | None:
    """Degrees, minutes and seconds as one number; the tag before holds the side."""
    sign = signs.get(_text(gps.get(tag - 1)).upper())
    parts = gps.get(tag)
    if sign is None or not isinstance(parts, tuple):
        return None
    numbers = [_number(part) for part in parts]  # pyright: ignore[reportUnknownVariableType]
    if len(numbers) != 3 or None in numbers:
        return None
    degrees, minutes, seconds = (number or 0 for number in numbers)
    total = degrees + minutes / 60 + seconds / 3600
    return round(sign * total, 6) if 0 <= total <= limit else None

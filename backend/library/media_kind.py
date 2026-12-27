"""Which file names are photos or videos; everything else is hidden."""

from enum import Enum
from pathlib import PurePath


class MediaKind(Enum):
    PHOTO = "photo"
    VIDEO = "video"


# Includes formats that browsers cannot show, so that no photo or video goes missing.
_PHOTOS = (
    "jpg jpeg png gif webp avif heic heif tif tiff bmp "
    "dng cr2 cr3 nef arw orf rw2 raf pef srw"
)
_VIDEOS = "mov mp4 m4v avi mkv webm 3gp mts m2ts mpg mpeg wmv"
_KINDS = {f".{extension}": MediaKind.PHOTO for extension in _PHOTOS.split()} | {
    f".{extension}": MediaKind.VIDEO for extension in _VIDEOS.split()
}


def media_kind(name: str) -> MediaKind | None:
    return _KINDS.get(PurePath(name).suffix.lower())

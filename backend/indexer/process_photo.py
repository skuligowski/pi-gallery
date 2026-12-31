"""Makes the thumbnail and preview of one photo and prints its details as JSON. Runs
in its own process, so a bad photo cannot harm the Indexer.

python -m indexer.process_photo PHOTO THUMBNAIL PREVIEW
"""

import io
import json
import os
import sys

from PIL import Image, ImageCms, ImageOps

from indexer.photo_details import read_details

THUMBNAIL_SIZE = 400
PREVIEW_SIZE = 1600
# Reading the JPG smaller than twice the preview would make it less sharp.
READ_SIZE = 2 * PREVIEW_SIZE


def process_photo(photo: str, thumbnail: str, preview: str) -> None:
    with Image.open(photo, formats=["JPEG"]) as image:
        profile = image.info.get("icc_profile")
        taken_at, details = read_details(image)
        # Turning the photo would write this again, which can fail when it is broken.
        image.info.pop("exif", None)
        image.draft(None, (READ_SIZE, READ_SIZE))
        upright = ImageOps.exif_transpose(image)
    # Not made from the preview, which is too low when the photo is a panorama.
    square = ImageOps.fit(
        upright, (THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.Resampling.LANCZOS
    )
    _save(square, profile, thumbnail)
    # Unlike fit, this never enlarges a small photo.
    upright.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE), Image.Resampling.LANCZOS)
    _save(upright, profile, preview)
    print(json.dumps({"taken_at": taken_at, "details": details}))


def _save(image: Image.Image, profile: bytes | None, output: str) -> None:
    converted = _to_srgb(image, profile)
    # Pillow would otherwise copy the old colour profile and camera data.
    converted.info.clear()
    with open(output, "wb") as file:
        converted.save(file, "WEBP", quality=75)
        file.flush()
        os.fsync(file.fileno())


def _to_srgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    if profile:
        try:
            converted = ImageCms.profileToProfile(
                image,
                ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                ImageCms.createProfile("sRGB"),  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
                outputMode="RGB",
            )
        except ImageCms.PyCMSError, OSError:
            pass  # a broken profile only makes the colours less exact
        else:
            if converted is not None:
                return converted
    return image.convert("RGB")


if __name__ == "__main__":
    process_photo(*sys.argv[1:])
